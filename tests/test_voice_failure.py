"""Synthetic speech failures. No audio, provider connection or real phone call."""

import asyncio
import inspect
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import ErrorFrame
from pipecat.utils.errors import ErrorCategory
from starlette.websockets import WebSocketDisconnect
from websockets.exceptions import ConnectionClosedError

from app.flow import Session
from app.record import verify_record
from app.voice_failure import VoiceFailureGuard


class Events:
    def __init__(self):
        self.listeners = defaultdict(list)
        self.is_usable = True

    def add_event_handler(self, name, handler):
        self.listeners[name].append(handler)

    async def emit(self, name, *args):
        for handler in self.listeners[name]:
            result = handler(self, *args)
            if inspect.isawaitable(result):
                await result


class Call:
    def __init__(self):
        self.events = []
        self.worker, self.stt, self.tts, self.carrier = Events(), Events(), Events(), Events()
        self.worker.cancel = AsyncMock()
        self.session = Session(synthetic=True)
        self.session.start()
        for reply in ("yes", "next", "48410 in hand, 1590 fee, 1095 every week, 56940 total", "yes", "no"):
            self.session.hear(reply)
        assert self.session.state == "final_consent"
        self.abandon = AsyncMock(side_effect=self._abandon)
        self.notify = AsyncMock()
        self.now = 0
        self.guard = VoiceFailureGuard(self.worker, self, notify=self.notify, clock=lambda: self.now)
        self.guard.install(self.stt, self.tts, self.carrier)

    async def _abandon(self, reason):
        self.events.extend(self.session.abandon(reason))

    async def start(self):
        await self.worker.emit("on_pipeline_started", object())

    async def error(self, origin=None, **kwargs):
        origin = origin or self.stt
        frame = ErrorFrame(processor=origin, error=kwargs.pop("error", "syntheticPrivateMarker"), **kwargs)
        await origin.emit("on_error", frame)
        await self.worker.emit("on_pipeline_error", frame)
        return frame

    def check(self):
        assert self.session.done and self.session.consent == "incomplete"
        assert [e.get("case") for e in self.events if e["type"] == "case"] == ["CALLBACK"]
        assert verify_record(self.events[-1]["record"])
        self.worker.cancel.assert_awaited_once()
        self.notify.assert_awaited_once()
        self.abandon.assert_awaited_once()
        assert self.notify.await_args.args[0]["case"] == "VOICE_UNAVAILABLE"
        for value in (self.events, self.worker.cancel.await_args, self.notify.await_args, self.abandon.await_args):
            assert "syntheticPrivateMarker" not in str(value)


def test_real_sdk_processor_surfaces_error_before_it_travels_upstream():
    from pipecat.processors.frame_processor import FrameProcessor

    async def run():
        c = Call()
        processor = FrameProcessor()
        processor.push_frame = AsyncMock()
        guard = VoiceFailureGuard(c.worker, c, notify=c.notify)
        guard.install(processor)
        await c.start()
        await processor.push_error("syntheticPrivateMarker", exception=ConnectionClosedError(None, None))
        assert guard.blocked
        assert "syntheticPrivateMarker" not in str(processor.push_frame.await_args)
        await guard.finish()
        c.check()

    asyncio.run(run())


def test_errors_count_once_per_frame_and_close_before_another_answer():
    async def run():
        c = Call()
        await c.start()
        for _ in range(2):
            await c.error()
            assert not c.guard.blocked
        await c.error()
        assert c.guard.blocked
        # The same failed socket can report one error per audio packet.
        for _ in range(4000):
            await c.error()
        await asyncio.gather(c.guard.finish(), c.guard.finish())
        c.check()

    asyncio.run(run())


def test_isolated_losses_discard_a_possibly_clipped_turn_then_allow_new_speech():
    async def run():
        c = Call()
        await c.start()
        assert not c.guard.retry_turn()
        for _ in range(4):
            await c.error(category=ErrorCategory.CONNECTIVITY)
            assert c.guard.retry_turn() and not c.guard.blocked
            assert not c.guard.retry_turn()
            c.now += 20
        assert c.session.state == "final_consent" and c.session.consent is None
        c.session.hear("no")
        await c.guard.finish()
        assert c.session.consent == "declined"
        c.worker.cancel.assert_not_awaited()
        c.abandon.assert_not_awaited()
        c.notify.assert_not_awaited()

    asyncio.run(run())


@pytest.mark.parametrize("source,kwargs", [
    ("stt", {"exception": ConnectionClosedError(None, None)}),
    ("stt", {"error": "sent 1011 keepalive ping timeout; syntheticPrivateMarker"}),
    ("tts", {"category": ErrorCategory.AUTHENTICATION}),
    ("tts", {"category": ErrorCategory.QUOTA}),
    ("carrier", {"exception": WebSocketDisconnect(1006)}),
    ("carrier", {"exception": BrokenPipeError("syntheticPrivateMarker")}),
])
def test_closed_socket_or_unrecoverable_failure_stops_immediately(source, kwargs):
    async def run():
        c = Call()
        await c.start()
        await c.error(getattr(c, source), **kwargs)
        assert c.guard.blocked
        await c.guard.finish()
        c.check()

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["setup", "start_timeout", "loader_timeout", "unusable", "fatal", "exit"])
def test_unavailable_service_or_unexpected_worker_exit_seals_once(failure):
    async def run():
        c = Call()
        if failure != "setup":
            await c.start()
        if failure == "setup":
            await c.error()
        elif failure == "start_timeout":
            await c.worker.emit("on_pipeline_timeout", object())
        elif failure == "loader_timeout":
            await c.worker.emit("on_setup_timeout")
        elif failure == "unusable":
            await c.stt.emit("on_usable_changed", False)
        elif failure == "fatal":
            frame = ErrorFrame(error="syntheticPrivateMarker")
            frame.fatal = True
            await c.worker.emit("on_pipeline_error", frame)
        await c.guard.finish()
        assert c.guard.blocked
        c.check()

    asyncio.run(run())


def test_failed_notice_cannot_prevent_cancellation_or_leak_provider_details(caplog):
    async def run():
        c = Call()
        await c.start()
        c.notify.side_effect = RuntimeError("syntheticPrivateMarker")
        await c.error(c.carrier, exception=WebSocketDisconnect())
        await c.guard.finish()
        c.check()
        assert "syntheticPrivateMarker" not in caplog.text

    asyncio.run(run())


def test_existing_record_is_not_rewritten_after_a_goodbye_audio_failure():
    async def run():
        c = Call()
        await c.start()
        before = c.session.hear("no")[-1]["record"]
        await c.error(c.tts, exception=ConnectionClosedError(None, None))
        await c.guard.finish()
        c.worker.cancel.assert_awaited_once()
        c.abandon.assert_not_awaited()
        assert c.session.record() == before and verify_record(before)

    asyncio.run(run())


def test_single_socket_error_reaches_the_actual_worker_and_cancels_without_any_audio():
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.pipeline.worker import PipelineWorker
    from pipecat.processors.frame_processor import FrameProcessor

    from app.voice import Brain, run_worker

    class LocalService(FrameProcessor):
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            await self.push_frame(frame, direction)

    async def run():
        service = LocalService()
        events = []
        brain = Brain(Session(synthetic=True), publish=events.append)
        worker = PipelineWorker(Pipeline([service, brain]), enable_rtvi=False)
        guard = VoiceFailureGuard(worker, brain)
        guard.install(service)

        @worker.event_handler("on_pipeline_started")
        async def inject(_worker, _frame):
            await service.push_error("socket closed", exception=ConnectionClosedError(None, None))

        await asyncio.wait_for(run_worker(worker), timeout=5)
        assert guard.blocked
        await guard.finish()
        assert [ev["case"] for ev in events if ev["type"] == "case"] == ["CALLBACK"]
        record = next(ev["record"] for ev in events if ev["type"] == "record")
        assert verify_record(record) and record["consent"] == "incomplete"

    asyncio.run(run())


def test_worker_that_cannot_cancel_closes_the_carrier_socket_once():
    async def run():
        c = Call()
        c.worker.cancel.side_effect = RuntimeError("syntheticPrivateMarker")
        close = AsyncMock()
        guard = VoiceFailureGuard(c.worker, c, notify=c.notify, close=close)
        guard.install(c.carrier)
        await c.start()
        await guard.finish()
        await guard.finish()
        close.assert_awaited_once_with()
        c.check()

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["temporary", "closed", "peer"])
def test_brain_cannot_accept_a_clipped_or_late_yes(failure):
    from app.voice import Brain

    async def run():
        c = Call()
        brain = Brain(c.session, publish=c.events.append)
        brain.push_frame = AsyncMock()
        worker, stt = Events(), Events()
        worker.cancel = AsyncMock()
        brain.failures = VoiceFailureGuard(worker, brain)
        brain.failures.install(stt)
        await worker.emit("on_pipeline_started", object())
        if failure == "peer":
            await brain.abandon("the line dropped")
        else:
            exc = TimeoutError() if failure == "temporary" else ConnectionClosedError(None, None)
            await stt.emit("on_error", ErrorFrame(error="synthetic loss", exception=exc))
        await brain._on_turn("Yes, I agree.")
        assert not any(e["type"] == "heard" for e in c.events)
        if failure == "temporary":
            assert c.session.state == "final_consent" and c.session.consent is None
            assert any(e["type"] == "say" for e in c.events)
            assert c.session.ledger.entries[-2]["kind"] == "nudged"
            await brain._on_turn("No")
            assert c.session.consent == "declined"
        await brain.failures.finish()
        records = [e["record"] for e in c.events if e["type"] == "record"]
        assert len(records) == 1 and verify_record(records[0])
        if failure != "temporary":
            assert records[0]["consent"] == "incomplete"

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["startup", "browser_setup", "stream", "hangup"])
def test_phone_worker_handles_prestart_failure_socket_loss_and_hangup_offline(monkeypatch, failure):
    """Exercise build_worker and Twilio serialization, replacing all network peers."""
    from pipecat.frames.frames import TTSSpeakFrame
    from pipecat.processors.frame_processor import FrameProcessor
    from pipecat.serializers.twilio import TwilioFrameSerializer
    from starlette.websockets import WebSocketState

    from app import voice

    class LocalSpeech(FrameProcessor):
        Settings = SimpleNamespace

        def __init__(self, **kwargs):
            super().__init__()
            self.is_stt = "keyterms" in kwargs
            services.append(self)

        async def setup(self, setup):
            await super().setup(setup)
            if self.is_stt and failure in ("startup", "browser_setup"):
                await self.push_error("synthetic setup failure")

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if not isinstance(frame, TTSSpeakFrame):
                await self.push_frame(frame, direction)

    services = []
    monkeypatch.setattr(voice, "SarvamSTTService", LocalSpeech)
    monkeypatch.setattr(voice, "SarvamTTSService", LocalSpeech)
    hangup = AsyncMock()
    monkeypatch.setattr(TwilioFrameSerializer, "_hang_up_call", hangup)

    async def run():
        events = []
        messages = asyncio.Queue()
        socket = SimpleNamespace(
            headers={}, client_state=WebSocketState.CONNECTED, application_state=WebSocketState.CONNECTED,
            close=AsyncMock(), send_text=AsyncMock(), send_json=AsyncMock(side_effect=events.append),
            send_bytes=AsyncMock(), receive=messages.get,
        )
        session = Session(synthetic=True)
        monkeypatch.setattr(voice, "make_session", lambda *args, **kwargs: session)
        run_worker = voice.run_worker

        async def run_and_disrupt(worker):
            if failure in ("stream", "hangup"):
                @worker.event_handler("on_pipeline_started")
                async def disrupt(_worker, _frame):
                    # Let the SDK finish dispatching its startup notification.
                    await asyncio.sleep(0)
                    if failure == "stream":
                        await services[0].push_error("synthetic loss", exception=ConnectionClosedError(None, None))
                    else:
                        await messages.put({"type": "websocket.disconnect"})

            await asyncio.wait_for(run_worker(worker), timeout=6)

        monkeypatch.setattr(voice, "run_worker", run_and_disrupt)
        if failure == "browser_setup":
            await voice.run_browser_session(socket, "en", "synthetic")
        else:
            await voice.run_phone_session(
                socket, lang="en", stream_sid="MZ_example", call_sid="CA_example", sarvam_key="synthetic",
                account_sid="AC_example", auth_token="synthetic", publish=events.append, time_limit=30,
            )
        assert session.consent == "incomplete" and verify_record(session.record())
        if failure == "browser_setup":
            socket.send_json.assert_awaited_once()
        else:
            hangup.assert_awaited_once()
            assert sum(e["type"] == "record" for e in events) == 1
            assert sum(e.get("case") == "CALLBACK" for e in events) == 1
        assert sum(e.get("case") == "VOICE_UNAVAILABLE" for e in events) == (failure != "hangup")
        if failure in ("startup", "browser_setup"):
            assert not any(e["type"] == "say" for e in events)
        socket.close.assert_awaited_once()

    asyncio.run(run())
