"""Per-call failure handling for Pipecat 1.17.

The Sarvam streaming STT adapter can keep sending audio after a socket
closes, reporting a nonfatal ErrorFrame for every packet. Do not wait for
the session limit or let a possibly clipped reply reach the decision gate.
"""

import asyncio
import inspect
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager

from starlette.websockets import WebSocketDisconnect
from websockets.exceptions import ConnectionClosed

logger = logging.getLogger(__name__)
REASON = "voice service unavailable"
ERROR_WINDOW = 5.0
ERROR_LIMIT = 3
_CLOSED = (ConnectionClosed, WebSocketDisconnect, ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


def unavailable_notice() -> dict:
    return {
        "type": "case", "case": "VOICE_UNAVAILABLE",
        "detail": "The voice connection failed. Start a new session or type instead.",
    }


@contextmanager
def _shutdown_step(warning: str) -> Iterator[None]:
    """Run one shutdown step. A failed step must never prevent carrier cancellation."""
    try:
        yield
    except (Exception, asyncio.CancelledError):  # noqa: BLE001 - Continue cleanup without logging SDK payloads.
        logger.warning(warning)


class VoiceFailureGuard:
    """One instance per worker, called only on the worker's event loop."""

    def __init__(self, worker, brain, *, notify: Callable[[dict], Awaitable[None] | None] | None = None,
                 close: Callable[[], Awaitable[None]] | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self._worker = worker
        self._brain = brain
        self._notify = notify
        self._close = close
        self._clock = clock
        self._recent = deque(maxlen=ERROR_LIMIT)
        self._started = False
        self._retry = False
        self._closing: asyncio.Task | None = None

    @property
    def blocked(self) -> bool:
        return self._closing is not None

    def install(self, *processors) -> None:
        # Processor handlers run synchronously before the SDK logs the error
        # and forwards it upstream. The worker hook also catches errors from
        # processors added by the SDK and frames sent directly upstream.
        for processor in processors:
            processor.add_event_handler("on_error", self._error)
            processor.add_event_handler("on_usable_changed", self._usability)
        self._worker.add_event_handler("on_pipeline_error", self._error)
        self._worker.add_event_handler("on_pipeline_started", self._start)
        self._worker.add_event_handler("on_setup_timeout", self._stop)
        self._worker.add_event_handler("on_pipeline_timeout", self._stop)

    def _start(self, _worker, _frame) -> None:
        self._started = True

    def _usability(self, _processor, usable: bool) -> None:
        if not usable:
            self._stop()

    def _error(self, source, frame) -> None:
        if frame.metadata.get("samjho_handled"):
            return
        frame.metadata["samjho_handled"] = True
        # Provider exception messages may include audio, query strings or
        # credentials. Do not keep the exception or print its contents.
        closed = isinstance(frame.exception, _CLOSED) or (
            isinstance(frame.error, str) and "keepalive ping timeout" in frame.error.lower()
        )
        frame.error = REASON
        frame.exception = None
        if self.blocked:
            return
        category = frame.category
        processor = frame.processor or source
        if (not self._started or closed or frame.fatal or not getattr(processor, "is_usable", True)
                or (category and (category.is_permanent or category.value == "quota"))):
            self._stop()
            return
        now = self._clock()
        self._recent.append(now)
        if len(self._recent) == ERROR_LIMIT and now - self._recent[0] <= ERROR_WINDOW:
            self._stop()
        else:
            self._retry = True

    def retry_turn(self) -> bool:
        """Discard the next transcript after a transient loss and repeat the prompt."""
        retry, self._retry = self._retry, False
        return retry

    def audio_unavailable(self) -> None:
        """Phone audio failed to start or a carrier write failed."""
        self._stop()

    def _stop(self, *_args) -> None:
        if not self.blocked:
            # Claim the shutdown before yielding. Cancelling directly from a
            # provider's setup task could cancel the handler itself.
            self._closing = asyncio.create_task(self._shutdown())

    async def _shutdown(self) -> None:
        logger.warning("Voice connection failed. Closing the session.")
        if not self._brain.session.done:
            # Brain waits up to four seconds for a turn already in progress.
            # Give it time to seal the record, even if the socket is gone.
            with _shutdown_step("Voice record delivery was interrupted."):
                await asyncio.wait_for(self._brain.abandon(REASON), timeout=5)
            if self._notify:
                with _shutdown_step("Voice connection notice was not delivered."):
                    notice = self._notify(unavailable_notice())
                    if inspect.isawaitable(notice):
                        await asyncio.wait_for(notice, timeout=1)
        # An SDK CancelFrame also asks the Twilio serializer to hang up.
        with _shutdown_step("Voice worker cancellation was interrupted."):
            await asyncio.wait_for(self._worker.cancel(reason=REASON), timeout=2)
            return
        if self._close:
            with _shutdown_step("Voice socket close was interrupted."):
                await asyncio.wait_for(self._close(), timeout=1)

    async def finish(self) -> None:
        """Call after the runner exits, before saving any consented replay."""
        if not self._brain.session.done:
            self._stop()
        if self._closing is not None:
            await asyncio.shield(self._closing)
        if getattr(self._brain, "pending_outcome", False):
            # A cancelled publisher can leave a sealed refusal in its thread.
            # Forward it before the watch closes without changing the decision.
            with _shutdown_step("Final voice record delivery was interrupted."):
                await asyncio.wait_for(self._brain.abandon(REASON), timeout=5)
