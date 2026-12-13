"""Spoken channels: the same Session as text mode, run by one Pipecat pipeline with two profiles.

    transport.input -> EchoGate -> Sarvam STT (saaras:v4, codemix)
        -> user aggregator (Silero VAD, speech-timeout turn end, profile's start and mute strategies)
        -> Brain (Session.hear, no LLM) -> Sarvam TTS (bulbul:v4-flash) -> transport.output

Browser (16 kHz, half duplex): laptop speakers leak the bot's voice into the mic and a plain WebSocket has no
echo cancellation, so the user is not heard while the bot speaks. The browser sends silence while it plays,
EchoGate zeroes mic audio while the bot speaks (plus a short tail), and AlwaysUserMuteStrategy drops turn frames
in that window. UI events go to the browser on the same socket as JSON.

Phone (8 kHz, Twilio Media Streams, barge-in): the handset cancels its own echo, so the caller may interrupt.
While the bot speaks, a turn starts only from a transcript of at least two words (so "haan" or "hmm" does not
cut it off), and the caller is muted outright (EchoGate and CriticalReadoutMute) while a reply that states
amounts is read out. UI events go to the watch hub (app/phone.py), never to Twilio.

Nothing here needs a key at import time; services are built per session.
"""

import asyncio
import inspect
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import cast

from fastapi import WebSocket
from loguru import logger

from app.voice_logging import configure_voice_logging

configure_voice_logging()

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    CancelFrame,
    EndWorkerFrame,
    Frame,
    InputAudioRawFrame,
    InterruptionFrame,
    LLMContextFrame,
    LLMContextUserTurnFrame,
    OutputTransportMessageFrame,
    OutputTransportMessageUrgentFrame,
    StartFrame,
    TTSSpeakFrame,
    UserStartedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.serializers.base_serializer import FrameSerializer
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)
from pipecat.turns.user_mute import AlwaysUserMuteStrategy, BaseUserMuteStrategy
from pipecat.turns.user_start import (
    MinWordsUserTurnStartStrategy,
    VADUserTurnStartStrategy,
)
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from app.browser_serializer import WIRE_RATE, BrowserSerializer
from app.challenge import VoiceChallenge
from app.flow import Session
from app.guide import Guide
from app.invest import SipPractice
from app.loan import SAMPLE_LOAN, Loan
from app.recording import Recorder
from app.sessions import make_session
from app.voice_failure import REASON, VoiceFailureGuard, unavailable_notice

SIP_TERMS = {
    "en": ["SIP", "NAV", "mutual fund", "invest", "thousand", "a month", "market crash", "check budget",
           "quiz me", "more units", "fewer units"],
    "hi": ["एस आई पी", "म्यूचुअल फंड", "हज़ार", "बजट", "गिरावट", "सवाल पूछो", "यूनिट"],
    "ml": ["എസ് ഐ പി", "രൂപ", "ആയിരം", "വിപണി", "ബജറ്റ്", "ചോദ്യം", "യൂണിറ്റ്"],
}
STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v4-flash"
# Female voices accepted by bulbul:v4-flash (checked against the live API, 27 Nov 2026).
VOICES = {"hi": "kavya_hi_conversational", "en": "ishita_en_customer", "ml": "kavya_hi_conversational"}
LANGS = {"hi": Language.HI, "en": Language.EN, "ml": Language.ML}
ML_TERMS = ["രൂപ", "ആയിരം", "ഗഡു", "ആഴ്ച", "ഇൻഷുറൻസ്", "വായ്പ", "EMI"]
# Recognition hints for the words a borrower uses about money.
# Do not bias recognition toward the expected answer to the schedule check.
KEYTERMS = ["हज़ार", "किस्त", "बीमा", "hazaar", "kisht", "bima", "EMI"]

# Silence before a turn ends. Answers with numbers get longer ("pachaas ... hazaar") so they are not cut;
# yes/no answers end faster.
NUMBER_TIMEOUT = 0.9
YES_NO_TIMEOUT = 0.6
YES_NO_STATES = {"consent", "alone", "private", "final_consent"}

# Mic audio stays muted this long after the bot stops, so the tail of its voice is not heard as the user.
ECHO_TAIL_SECS = 0.25
SESSION_TIMEOUT_SECS = 480
# Wait for a phone prompt to start playing. Never count the caller's thinking time.
PHONE_AUDIO_TIMEOUT = 25.0
PHONE_WRITE_TIMEOUT = 3.0
# Phone only: after this much silence once Samjho stops, it asks again, at most MAX_NUDGES times in a row. On the
# English self-test a soft "next" never reached the speech detector and the line sat silent for almost 2 minutes.
IDLE_NUDGE_SECS = 12.0
MAX_NUDGES = 2
MAX_SESSIONS = 4
# Words needed to interrupt the bot on the phone.
BARGE_IN_MIN_WORDS = 2
# A reply that states an amount ("... रुपये", "Rs 1,095", digits) is read without interruption.
_AMOUNT = re.compile(r"\d|रुपये|रुपए|രൂപ|\bRs\b")

_active = 0

Publish = Callable[[dict], Awaitable[None] | None]

# From the end of her speech to the turn being handed over: speech timeout (up to 0.9 s) plus the last
# transcript. A reading longer than that plus the time since the turn arrived started before the turn.
_TURN_RELEASE_MAX_SECS = 3.0


def plausible_latency(seconds: float, last_turn_at: float | None, now: float) -> bool:
    """False for a reading timed from a sound she made before this turn (for example while Samjho spoke)."""
    if last_turn_at is None:
        return False
    return seconds <= (now - last_turn_at) + _TURN_RELEASE_MAX_SECS


@dataclass(frozen=True)
class Profile:
    name: str
    sample_rate: int
    half_duplex: bool


BROWSER = Profile("browser", WIRE_RATE, True)
PHONE = Profile("phone", 8000, False)


class _PhoneSocket:
    """Surface failed carrier writes before the SDK catches and logs them.

    Twilio uses text for both media and control messages. Other socket methods
    and connection state belong to the original accepted WebSocket.
    """

    def __init__(self, socket: WebSocket) -> None:
        self.socket = socket
        self.failures: VoiceFailureGuard | None = None

    def __getattr__(self, name: str):
        return getattr(self.socket, name)

    async def send_text(self, data: str) -> None:
        if self.failures and self.failures.blocked:
            return
        try:
            async with asyncio.timeout(PHONE_WRITE_TIMEOUT):
                await self.socket.send_text(data)
        except Exception:  # noqa: BLE001 - The error can contain the media packet.
            if self.failures:
                self.failures.audio_unavailable()
            raise ConnectionError("Phone output failed") from None


class StateSpeechTimeout(SpeechTimeoutUserTurnStopStrategy):
    """Speech-timeout turn end whose timeout follows the Session state, read when each pause begins."""

    def __init__(self, session: Session | Guide | VoiceChallenge | SipPractice) -> None:
        self._session = session
        super().__init__(user_speech_timeout=NUMBER_TIMEOUT)

    @property
    def _user_speech_timeout(self) -> float:  # read by the base class when it arms its timer
        return YES_NO_TIMEOUT if self._session.state in YES_NO_STATES else NUMBER_TIMEOUT

    @_user_speech_timeout.setter
    def _user_speech_timeout(self, value: float) -> None:
        pass  # fixed by state, not by the constructor


class QuietVADStart(VADUserTurnStartStrategy):
    """Starts a turn on voice activity only while the bot is silent; while it speaks, words decide (MinWords)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._bot_speaking = False

    async def process_frame(self, frame: Frame) -> None:
        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False
        elif not self._bot_speaking:
            await super().process_frame(frame)


class CriticalReadoutMute(BaseUserMuteStrategy):
    """Mutes the caller while the bot reads a reply that states amounts (Brain.critical)."""

    def __init__(self, brain: "Brain") -> None:
        super().__init__()
        self._brain = brain
        self._bot_speaking = False

    async def process_frame(self, frame: Frame) -> bool:
        await super().process_frame(frame)
        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False
        return self._bot_speaking and self._brain.critical


class EchoGate(FrameProcessor):
    """Replaces mic audio with silence while the bot speaks and for a short tail after.

    With `only_if`, it gates only while that returns True (phone: replies that state amounts), so muted speech
    never reaches the STT buffer and cannot leak into the next turn's transcript.
    """

    def __init__(self, tail_secs: float = ECHO_TAIL_SECS, only_if: Callable[[], bool] | None = None) -> None:
        super().__init__()
        self._tail = tail_secs
        self._only_if = only_if
        self._bot_speaking = False
        self._open_at = 0.0

    def _closed(self) -> bool:
        if self._only_if is not None and not self._only_if():
            return False
        return self._bot_speaking or time.monotonic() < self._open_at

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False
            self._open_at = time.monotonic() + self._tail
        elif isinstance(frame, InputAudioRawFrame) and self._closed():
            frame = InputAudioRawFrame(
                audio=bytes(len(frame.audio)), sample_rate=frame.sample_rate, num_channels=frame.num_channels
            )
        await self.push_frame(frame, direction)


class Brain(FrameProcessor):
    """Takes each finished user turn, runs it through the Session, sends the events and speaks the replies.

    The user aggregator broadcasts LLMContextUserTurnFrame (the turn's text) and then pushes LLMContextFrame
    to run an LLM. There is no LLM here: the text goes to Session.hear() and the context frame is dropped.

    Events go to `publish` when given (phone: the watch hub), otherwise down the pipeline to the browser.
    With a recorder (consented demo replay), every event is also kept with its time.
    """

    def __init__(
        self,
        session: Session | Guide | VoiceChallenge | SipPractice,
        publish: Publish | None = None,
        recorder: Recorder | None = None,
        idle_secs: float | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        self.failures: VoiceFailureGuard | None = None
        self.recorder = recorder
        self.turn = 0
        self.last_turn_at: float | None = None
        self.critical = False
        self.nudges = 0
        self._publish = publish
        self._ending = False
        self._idle_secs = idle_secs
        self._idle_task: asyncio.Task | None = None
        self._audio_deadline: asyncio.TimerHandle | None = None
        self._prompt_pending = False
        self._prompt_started = False
        self._prompt_cut = False
        self._early_speech = False
        self._speech_before_audio = False
        self._interrupted: list[asyncio.Future] = []  # turns cancelled by her speaking again, replies not yet spoken
        self._work: asyncio.Future | None = None  # the turn being worked out now, finished before a dropped call seals

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, VADUserStartedSpeakingFrame):
            # A new sound after playback replaces an earlier false start.
            self._early_speech = self._prompt_pending
            # Recognition can finish after playback even when the reply began before it.
            self._speech_before_audio = self._prompt_pending and not self._prompt_started
        if self._prompt_pending:
            if isinstance(frame, BotStartedSpeakingFrame):
                self._cancel_audio_deadline()
                self._prompt_started = True
            elif isinstance(frame, BotStoppedSpeakingFrame) and self._prompt_started:
                self._prompt_pending = self._prompt_cut
            elif isinstance(frame, (UserStartedSpeakingFrame, InterruptionFrame)):
                # Audio output also emits "stopped" when it is cut short. Remember
                # the start of her speech even if recognition finishes much later.
                self._prompt_cut = True
                if not self._prompt_started:
                    self._speech_before_audio = True
        if isinstance(frame, (BotStoppedSpeakingFrame, VADUserStoppedSpeakingFrame)):
            # A brief noise can start VAD without yielding a transcript. Re-arm the
            # phone's bounded reminder even when no user turn reaches the brain.
            self._arm_idle()
            await self.push_frame(frame, direction)
        elif isinstance(frame, (BotStartedSpeakingFrame, UserStartedSpeakingFrame, VADUserStartedSpeakingFrame)):
            await self._cancel_idle()
            await self.push_frame(frame, direction)
        elif isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            # Off the event loop: Session may call Gemini, and audio must keep flowing meanwhile.
            if not self.session.done and not (self.failures and self.failures.blocked):
                await self._emit(await asyncio.to_thread(self.session.start))
        elif isinstance(frame, LLMContextUserTurnFrame):
            if direction == FrameDirection.DOWNSTREAM and not frame.speculation:
                await self._on_turn(frame.text)
        elif isinstance(frame, LLMContextFrame):
            pass
        else:
            await self.push_frame(frame, direction)

    def wait_for_phone_audio(self) -> None:
        if self._idle_secs is None or self.failures is None or self.failures.blocked:
            return
        self._prompt_pending = True
        self._prompt_started = self._prompt_cut = self._early_speech = self._speech_before_audio = False
        if self._audio_deadline is None:
            self._audio_deadline = asyncio.get_running_loop().call_later(
                PHONE_AUDIO_TIMEOUT, self.failures.audio_unavailable
            )

    def _cancel_audio_deadline(self) -> None:
        if self._audio_deadline is not None:
            self._audio_deadline.cancel()
            self._audio_deadline = None

    def _arm_idle(self) -> None:
        if self._idle_secs is None or self.session.done or self._ending or self._idle_task is not None:
            return
        self._idle_task = self.create_task(self._idle_wait(self._idle_secs))

    async def _cancel_idle(self) -> None:
        task, self._idle_task = self._idle_task, None
        if task is not None:
            await self.cancel_task(task)

    async def _idle_wait(self, secs: float) -> None:
        await asyncio.sleep(secs)
        # Cleared before speaking, so the nudge's own BotStartedSpeakingFrame does not cancel this task mid-reply.
        self._idle_task = None
        if (self.session.done or self._ending or self.nudges >= MAX_NUDGES or self._audio_deadline is not None
                or (self.failures and self.failures.blocked) or (self._work and not self._work.done())):
            return
        self.nudges += 1
        logger.info(f"Samjho nudge {self.nudges} [{self.session.state}] after {secs:.0f} s of silence")
        if self._prompt_pending and isinstance(self.session, Session):
            repair = self.session.interrupted_prompt("")
            if repair is not None:
                await self._emit(repair)
                return
        await self._emit(self.session.nudge())

    async def cleanup(self) -> None:
        self._cancel_audio_deadline()
        await self._cancel_idle()
        await super().cleanup()

    async def _on_turn(self, text: str) -> None:
        if self._ending or (self.failures and self.failures.blocked):
            return
        await self._cancel_idle()
        if self.session.done and not self._interrupted:
            return
        self.nudges = 0
        self.turn += 1
        self.last_turn_at = time.monotonic()
        logger.info(f"Samjho voice turn {self.turn} [{self.session.state}]")
        # Off the event loop: a question can take up to 3 s (Gemini), audio and the serializer keep flowing.
        # Shielded: when she speaks again at once, the interruption cancels this task, but Session.hear has already
        # moved on and logged its reply. On the 30 Nov retest "कितने रुपये देना होगा?" was answered in the record and
        # never spoken. The reply is kept and spoken with the next one.
        # The interrupted turn finishes first: Session is not safe to use from two threads at once.
        earlier = await self._take_interrupted()
        if self.session.done:
            # A refusal can finish in the thread after the publisher was cancelled.
            # Forward its sealed outcome once without replaying a private recap.
            await self._emit([event for event in earlier if event["type"] != "say"])
            return
        if self.failures and self.failures.blocked:
            return
        retry = self.failures and self.failures.retry_turn()
        missed = earlier or self._prompt_pending or self._early_speech
        if missed and isinstance(self.session, Session) and self.session.state in YES_NO_STATES:
            # She interrupted before this question finished. A new listener
            # may be present. Never prepend the old private prompt.
            started = self._prompt_started and not self._speech_before_audio and not earlier
            earlier = [event for event in earlier if event["type"] != "say"]
            repair = self.session.interrupted_prompt("" if retry else text, started=started)
            if repair is not None:
                await self._emit(earlier + repair)
                return
        if retry:
            await self._emit(earlier + self.session.nudge())
            return
        work = asyncio.ensure_future(asyncio.to_thread(self.session.hear, text))
        self._work = work
        try:
            events = await asyncio.shield(work)
        except asyncio.CancelledError:
            self._interrupted.append(work)
            raise
        if self.session.done:
            earlier = [event for event in earlier if event["type"] != "say"]
        await self._emit(earlier + events)

    async def _take_interrupted(self) -> list[dict]:
        """The replies of turns an interruption cancelled, in order, once their work is done."""
        out: list[dict] = []
        while self._interrupted:
            try:
                res = await asyncio.shield(self._interrupted[0])
            except asyncio.CancelledError:
                raise  # still queued for the next turn
            except Exception as exc:  # noqa: BLE001 - arbitrary interrupted task, never log its payload
                logger.warning(f"Samjho could not recover an interrupted reply: {type(exc).__name__}")
                res = []
            self._interrupted.pop(0)
            out += res
        return out

    @property
    def pending_outcome(self) -> bool:
        return self.session.done and bool(self._interrupted)

    async def abandon(self, reason: str) -> None:
        """Seal an unfinished session when the call drops; the events still reach the watcher and the replay."""
        self._cancel_audio_deadline()
        await self._cancel_idle()
        # A turn still being worked out in its thread finishes first: Session is not safe to use from two threads,
        # and a late entry after the seal would make the record disagree with it (code review, 30 Nov).
        for work in {self._work, *self._interrupted}:
            if work is not None and not work.done():
                try:
                    await asyncio.wait_for(asyncio.shield(work), 4)
                except Exception as exc:  # noqa: BLE001 - a failed task must still seal an interrupted call
                    logger.warning(f"Samjho lost a call during a turn: {type(exc).__name__}")
        pending = []
        if self.pending_outcome and all(work.done() for work in self._interrupted):
            pending = [ev for ev in await self._take_interrupted() if ev["type"] != "say"]
        for ev in pending + self.session.abandon(reason):
            try:
                await self.send_event(ev)
            except Exception as exc:  # noqa: BLE001 - custom publishers must not prevent hangup
                logger.warning(f"Samjho could not send the abandoned record: {type(exc).__name__}")

    async def send_event(self, ev: dict) -> None:
        if self.recorder is not None:
            self.recorder.event(ev)
        if self._publish is None:
            # Not urgent on purpose: the TTS queues it behind any audio still playing, so events stay in order.
            await self.push_frame(OutputTransportMessageFrame(message=ev))
        else:
            result = self._publish(ev)
            if inspect.isawaitable(result):
                await result

    async def _emit(self, events: list[dict]) -> None:
        says = []
        for ev in events:
            await self.send_event(ev)
            if ev["type"] == "say" and ev["text"].strip():
                says.append(ev["text"].strip())
        if says:
            self.critical = any(_AMOUNT.search(s) for s in says)
            self.wait_for_phone_audio()
            # One utterance per reply: separate TTS contexts make the bot "stop speaking" between lines,
            # which would unmute the user mid-reply and let a stray word cut the rest of the explanation.
            await self.push_frame(TTSSpeakFrame(" ".join(says), append_to_context=False))
        if self.session.done and not self._ending:
            self._ending = True
            # Downstream, so the goodbye is played out before the pipeline ends (and the phone hangs up).
            await self.push_frame(EndWorkerFrame(reason="session complete"))


def build_worker(
    websocket: WebSocket,
    session: Session | Guide | VoiceChallenge | SipPractice,
    profile: Profile,
    serializer: FrameSerializer,
    api_key: str,
    publish: Publish | None = None,
    session_timeout: int = SESSION_TIMEOUT_SECS,
    recorder: Recorder | None = None,
) -> tuple[PipelineWorker, Brain]:
    lang = session.lang
    rate = profile.sample_rate
    transport = FastAPIWebsocketTransport(
        websocket,
        FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=serializer,
            session_timeout=session_timeout,
        ),
    )
    stt = SarvamSTTService(
        api_key=api_key,
        mode="codemix",
        sample_rate=rate,
        keyterms=SIP_TERMS[lang] if isinstance(session, SipPractice) else ML_TERMS if lang == "ml" else KEYTERMS,
        settings=SarvamSTTService.Settings(model=STT_MODEL, language=LANGS[lang]),
    )
    tts = SarvamTTSService(
        api_key=api_key,
        sample_rate=rate,
        settings=SarvamTTSService.Settings(model=TTS_MODEL, voice=VOICES[lang], language=LANGS[lang], pace=1.0),
    )
    vad = SileroVADAnalyzer(
        sample_rate=rate, params=VADParams(confidence=0.7, start_secs=0.2, stop_secs=0.2, min_volume=0.6)
    )
    # The browser is push-to-talk: silence there means she has not pressed the button yet, so no nudge.
    brain = Brain(session, publish, recorder, idle_secs=None if profile.half_duplex else IDLE_NUDGE_SECS)

    if profile.half_duplex:
        strategies = UserTurnStrategies(stop=[StateSpeechTimeout(session)])
        mutes: list[BaseUserMuteStrategy] = [AlwaysUserMuteStrategy()]
    else:
        strategies = UserTurnStrategies(
            start=[QuietVADStart(), MinWordsUserTurnStartStrategy(min_words=BARGE_IN_MIN_WORDS)],
            stop=[StateSpeechTimeout(session)],
        )
        mutes = [CriticalReadoutMute(brain)]
    aggregators = LLMContextAggregatorPair(
        LLMContext(),
        user_params=LLMUserAggregatorParams(
            vad_analyzer=vad,
            user_turn_strategies=strategies,
            user_mute_strategies=mutes,
            empty_user_turn=None,
        ),
    )

    gate = EchoGate() if profile.half_duplex else EchoGate(tail_secs=0.0, only_if=lambda: brain.critical)
    head = [transport.input(), gate]
    tail = []
    if recorder is not None:
        # After the output, so it hears both sides: the user's audio as it came in, Samjho's as it was sent.
        audio = AudioBufferProcessor(sample_rate=rate, num_channels=1, auto_start_recording=True)

        @audio.event_handler("on_recording_started")
        async def on_recording_started(_processor) -> None:
            recorder.restart_clock()

        @audio.event_handler("on_audio_data")
        async def on_audio_data(_processor, pcm: bytes, sample_rate: int, _channels: int) -> None:
            recorder.add_audio(pcm, sample_rate)

        tail = [audio]
    pipeline = Pipeline([*head, stt, aggregators.user(), brain, tts, transport.output(), *tail])

    latency = UserBotLatencyObserver()
    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(audio_in_sample_rate=rate, audio_out_sample_rate=rate, enable_metrics=True),
        observers=[latency],
        enable_rtvi=False,
    )
    # A broken speech connection cannot reliably carry its own last UI event.
    async def direct_notice(event: dict) -> None:
        await websocket.send_json(event)

    brain.failures = VoiceFailureGuard(worker, brain, notify=publish or direct_notice,
                                       close=getattr(websocket, "close", None))
    brain.failures.install(stt, tts, transport.input(), transport.output())

    @latency.event_handler("on_latency_measured")
    async def on_latency(_observer, seconds: float) -> None:
        ms = round(seconds * 1000)
        if not plausible_latency(seconds, brain.last_turn_at, time.monotonic()):
            # The clock started at a sound she made while Samjho was still talking (on the first real call,
            # "hello" during the greeting gave 16.4 s for a reply that took about 1.3 s). Not a real turn.
            logger.info(f"Samjho {profile.name} turn {brain.turn}: dropped a stale reading of {ms} ms")
            return
        logger.info(f"Samjho {profile.name} turn {brain.turn}: {ms} ms end of speech to first bot audio")
        ev = {"type": "latency", "turn": brain.turn, "ms": ms}
        if publish is None:
            if recorder is not None:
                recorder.event(ev)
            await worker.queue_frame(OutputTransportMessageUrgentFrame(message=ev))
        else:
            await brain.send_event(ev)

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(_transport, _ws) -> None:
        await brain.abandon("the line dropped")
        await worker.cancel(reason="client disconnected")

    @transport.event_handler("on_session_timeout")
    async def on_timeout(_transport, _ws) -> None:
        await brain.abandon("the time limit was reached")
        await worker.cancel(reason="session timeout")

    return worker, brain


async def run_worker(worker: PipelineWorker) -> None:
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await runner.run()


async def save_recording(recorder: Recorder | None) -> None:
    if recorder is not None:
        try:
            await asyncio.to_thread(recorder.save)
        except Exception as e:  # noqa: BLE001 - optional recording must not prevent cleanup
            logger.warning(f"Could not save the replay: {e.__class__.__name__}")


async def run_browser_session(websocket: WebSocket, lang: str, api_key: str, record: bool = False,
                              *, viewer: str = "", loan: Loan = SAMPLE_LOAN, guide: bool = False,
                              lab: bool = False, invest: bool = False) -> None:
    """Runs one spoken session on an accepted WebSocket until it ends or the browser leaves.

    record=True only when the person speaking ticked the consent box to be saved as a demo replay.
    """
    global _active
    if _active >= MAX_SESSIONS:
        await websocket.send_json({"type": "case", "case": "BUSY", "detail": "Too many live sessions, try again"})
        await websocket.close()
        return
    _active += 1
    try:
        if invest:
            session = SipPractice(lang)
            recorder = None
        elif guide or lab:
            session = VoiceChallenge(lang) if lab else Guide(loan, lang)
            recorder = None
        else:
            session = make_session(loan, lang=lang, recording=bool(record))
            session.meta.update(channel="browser", viewer=viewer)
            recorder = Recorder(session, "browser") if record else None
        worker, brain = build_worker(websocket, session, BROWSER, BrowserSerializer(), api_key, recorder=recorder)
        try:
            await run_worker(worker)
        finally:
            if brain and brain.failures:
                await brain.failures.finish()
            await save_recording(recorder)
    finally:
        _active -= 1


async def run_phone_session(
    websocket: WebSocket,
    *,
    lang: str,
    stream_sid: str,
    call_sid: str,
    sarvam_key: str,
    account_sid: str,
    auth_token: str,
    publish: Publish,
    time_limit: int,
    record: bool = False,
    masked: str = "",
    viewer: str = "",
    loan: Loan = SAMPLE_LOAN,
) -> Session:
    """Runs one spoken session on a Twilio Media Stream; hangs up when the session ends."""
    from pipecat.serializers.twilio import TwilioFrameSerializer

    serializer = TwilioFrameSerializer(
        stream_sid,
        call_sid=call_sid,
        account_sid=account_sid,
        auth_token=auth_token,
        params=TwilioFrameSerializer.InputParams(
            audio_in_sample_rate=PHONE.sample_rate, audio_out_sample_rate=PHONE.sample_rate, auto_hang_up=True
        ),
    )
    session = make_session(loan, lang=lang, recording=bool(record))
    session.meta.update(channel="phone", borrower=masked, viewer=viewer)
    recorder = Recorder(session, "phone") if record else None
    carrier = _PhoneSocket(websocket)
    brain = None
    try:
        try:
            worker, brain = build_worker(
                cast(WebSocket, carrier),
                session,
                PHONE,
                serializer,
                sarvam_key,
                publish=publish,
                session_timeout=time_limit + 30,
                recorder=recorder,
            )
        except Exception:  # noqa: BLE001 - The SDK can fail before its error hooks exist.
            fallback = Brain(session, publish, recorder)
            await fallback.abandon(REASON)
            await fallback.send_event(unavailable_notice())
            return session
        carrier.failures = brain.failures
        brain.wait_for_phone_audio()
        await run_worker(worker)
    finally:
        if brain is not None and brain.failures:
            brain._cancel_audio_deadline()
            await brain.failures.finish()
        if brain is None or (brain.failures and brain.failures.blocked):
            # A setup failure can strand the cancellation frame before the output transport.
            # TwilioFrameSerializer protects against a second hangup on the same call.
            try:
                await asyncio.wait_for(serializer.serialize(CancelFrame(reason=REASON)), timeout=3)
            except Exception:  # noqa: BLE001 - SDK exceptions can include credentials
                logger.warning("Could not confirm the fallback hangup")
        if brain is None:
            try:
                await asyncio.wait_for(websocket.close(), timeout=1)
            except Exception:  # noqa: BLE001 - Closing a disconnected socket can fail.
                logger.warning("The phone socket was already closed")
        await save_recording(recorder)
    return session
