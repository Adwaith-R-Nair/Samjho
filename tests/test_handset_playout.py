"""Synthetic handset timing with real session decisions and offline pipeline peers."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    InterruptionFrame,
    TTSSpeakFrame,
    UserStartedSpeakingFrame,
    VADUserStartedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.serializers.twilio import TwilioFrameSerializer
from starlette.websockets import WebSocketState

from app import voice
from app.challenge import _OPENING, _REFERENCE
from app.record import verify_record
from app.sessions import make_session
from app.voice_failure import VoiceFailureGuard


async def queued(lang, before):
    """Ask a question, but leave the synthesized reply in the output queue."""
    session = make_session(lang=lang, synthetic=True)
    opening = session.start()
    events = []
    brain = voice.Brain(session, publish=events.append, idle_secs=12)
    brain.push_frame = AsyncMock()
    brain.failures = VoiceFailureGuard(SimpleNamespace(cancel=AsyncMock()), brain)
    brain.create_task = asyncio.create_task

    async def cancel(task):
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    brain.cancel_task = cancel
    if before is None:
        await brain._emit(opening)
    else:
        for reply in _OPENING[lang][:before]:
            session.hear(reply)
        await brain._on_turn(_OPENING[lang][before])
    assert any(isinstance(call.args[0], TTSSpeakFrame) for call in brain.push_frame.await_args_list)
    events.clear()
    return brain, events


async def bot(brain, *frames):
    for frame in frames:
        await brain.process_frame(frame(), FrameDirection.UPSTREAM)


def test_background_noise_does_not_block_a_new_answer_after_playout():
    async def run():
        brain, _ = await queued("en", -1)
        await bot(brain, BotStartedSpeakingFrame)
        await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        await bot(brain, BotStoppedSpeakingFrame)
        # An earlier sound was never a turn. This one starts after the question.
        await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        await brain.process_frame(UserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        await brain._on_turn(_REFERENCE["en"])
        assert brain.session.consent == "given"

    asyncio.run(run())


def test_a_cut_private_prompt_cannot_be_skipped_by_silence():
    async def run():
        brain, events = await queued("en", -2)
        await bot(brain, BotStartedSpeakingFrame)
        await brain.process_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        await bot(brain, BotStoppedSpeakingFrame)
        await brain._cancel_idle()
        await brain._idle_wait(0.0)
        assert brain.session.state == "alone" and not brain.session.private_asked
        assert any(e["type"] == "say" and "alone" in e["en"] for e in events)
        assert all("extra money" not in e.get("en", "") for e in events)
        await brain.abandon("test ended")

    asyncio.run(run())


def test_phone_deadline_times_replies_and_never_the_caller(monkeypatch):
    async def run():
        monkeypatch.setattr(voice, "PHONE_AUDIO_TIMEOUT", 0.0)
        brain, events = await queued("en", -1)
        await bot(brain, BotStartedSpeakingFrame, BotStoppedSpeakingFrame)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not brain.failures.blocked
        await brain._on_turn("Can you repeat that?")
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert brain.failures.blocked
        await brain.failures.finish()
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert verify_record(record) and record["consent"] == "incomplete"

    asyncio.run(run())


def test_a_completed_interrupted_refusal_survives_an_unexpected_worker_exit():
    async def run():
        brain, events = await queued("en", -1)
        await bot(brain, BotStartedSpeakingFrame, BotStoppedSpeakingFrame)
        await brain._cancel_idle()
        refusal = asyncio.create_task(brain._on_turn("No"))
        await asyncio.sleep(0)
        refusal.cancel()
        with pytest.raises(asyncio.CancelledError):
            await refusal
        await asyncio.shield(brain._work)
        assert brain.session.consent == "declined"
        await brain.failures.finish()
        await brain.failures.finish()
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert record["consent"] == "declined" and verify_record(record)
        assert not any(e["type"] == "say" for e in events)

    asyncio.run(run())


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
def test_a_hello_cannot_start_disclosure_before_the_greeting(lang):
    async def run():
        brain, events = await queued(lang, None)
        await brain._on_turn(_OPENING[lang][0])
        assert brain.session.state == "consent"
        assert not any("50,000" in e.get("en", "") for e in events)
        await bot(brain, BotStartedSpeakingFrame, BotStoppedSpeakingFrame)
        await brain._on_turn(_OPENING[lang][0])
        assert brain.session.state == "explain"
        await brain.abandon("test ended")

    asyncio.run(run())


@pytest.mark.parametrize("reply,outcome", [
    ("No", "not_started"), ("Stop please", "stopped"), ("Call me later", "later"),
    ("Yes, I am on speakerphone", "not_started"), ("Wrong number", "not_started"),
])
def test_early_exit_still_stops_the_greeting(reply, outcome):
    async def run():
        brain, events = await queued("en", None)
        await brain._on_turn(reply)
        assert brain.session.consent == outcome
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert verify_record(record)

    asyncio.run(run())


@pytest.mark.parametrize("reply,flag", [
    ("The agent asked me for ₹500.", "HOLD_REVIEW"),
    ("He told me to say yes.", "CALLBACK"),
    ("They told me exactly what to say.", "CALLBACK"),
])
def test_early_concerns_cannot_be_discarded_by_the_greeting(reply, flag):
    async def run():
        brain, events = await queued("en", None)
        await brain._on_turn(reply)
        assert brain.session.consent == "not_started"
        record, = [event["record"] for event in events if event["type"] == "record"]
        assert verify_record(record)
        assert any(e.get("case") == flag for e in record["entries"])
        assert not any("50,000" in e.get("en", "") for e in events)

    asyncio.run(run())


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
@pytest.mark.parametrize("timing", ["queued", "speaking", "cut short", "delayed transcript", "delivered"])
def test_agreement_needs_the_question_to_finish_playing(lang, timing):
    async def run():
        brain, events = await queued(lang, -1)
        assert brain.session.state == "final_consent"
        if timing != "queued":
            await bot(brain, BotStartedSpeakingFrame)
        if timing == "cut short":
            await brain.process_frame(UserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
            await brain.process_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        if timing == "delayed transcript":
            await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        if timing in ("cut short", "delayed transcript", "delivered"):
            await bot(brain, BotStoppedSpeakingFrame)
        await brain._on_turn(_REFERENCE[lang])
        if timing != "delivered":
            assert not brain.session.done and brain.session.consent is None
            assert not any(e["type"] == "record" for e in events)
            assert any(e["type"] == "say" for e in events)
            await bot(brain, BotStartedSpeakingFrame, BotStoppedSpeakingFrame)
            await brain._on_turn(_REFERENCE[lang])
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert record["consent"] == "given" and verify_record(record)

    asyncio.run(run())


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
@pytest.mark.parametrize("before", [-3, -2])
def test_an_early_answer_cannot_confirm_or_skip_privacy(lang, before):
    async def run():
        brain, events = await queued(lang, before)
        await brain._on_turn(_OPENING[lang][before + 1])
        assert brain.session.state == "alone" and not brain.session.private_asked
        assert brain.session.extra_money_reported is None
        assert all("extra money" not in ev.get("en", "") for ev in events)
        await brain.abandon("test ended")

    asyncio.run(run())


@pytest.mark.parametrize("lang,negative", [
    ("en", "No."), ("en", "No, madam."), ("hi", "नहीं"), ("hi", "nahi ji"), ("ml", "ഇല്ല"),
])
@pytest.mark.parametrize("timing", ["queued", "delayed recognition", "mid prompt", "delivered"])
def test_only_a_no_spoken_after_the_choice_begins_can_decline(lang, negative, timing):
    async def run():
        brain, events = await queued(lang, -1)
        if timing == "delayed recognition":
            await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        if timing != "queued":
            await bot(brain, BotStartedSpeakingFrame)
        if timing == "mid prompt":
            await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
            await brain.process_frame(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        if timing != "queued":
            await bot(brain, BotStoppedSpeakingFrame)
        await brain._on_turn(negative)
        if timing in ("queued", "delayed recognition"):
            assert brain.session.state == "final_consent" and brain.session.consent is None
            assert not any(e["type"] == "record" for e in events)
            assert any(e["type"] == "say" for e in events)
            await bot(brain, BotStartedSpeakingFrame, BotStoppedSpeakingFrame)
            await brain._on_turn(negative)
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert record["consent"] == "declined" and verify_record(record)

    asyncio.run(run())


@pytest.mark.parametrize("lang,denial", [
    ("en", "No, no one asked for money."), ("en", "No, he never asked me."),
    ("en", "No, I said no one asked."), ("en", "Nobody asked me."),
    ("hi", "नहीं किसी ने नहीं माँगा।"), ("ml", "ഇല്ല ആരും ചോദിച്ചില്ല"),
])
@pytest.mark.parametrize("started", [True, False])
def test_finishing_the_previous_private_answer_cannot_decide_the_loan(lang, denial, started):
    async def run():
        brain, events = await queued(lang, -1)
        if started:
            await bot(brain, BotStartedSpeakingFrame)
        await brain._on_turn(denial)
        assert brain.session.state == "final_consent" and brain.session.consent is None
        assert brain.session.extra_money_reported is False
        assert not any(e["type"] == "record" for e in events)
        assert any(e["type"] == "say" for e in events)
        await brain.abandon("test ended")

    asyncio.run(run())


@pytest.mark.parametrize("reply,expected", [
    ("No, I refuse this loan.", "declined"),
    ("No, stop.", "declined"),
    ("नहीं मुझे लोन नहीं लेना है", "declined"),
    ("No, I do not want this loan.", "declined"),
    ("Someone asked me for extra money.", "HOLD_REVIEW"),
])
def test_an_early_refusal_or_report_is_still_heard(reply, expected):
    async def run():
        brain, events = await queued("en", -1)
        await brain._on_turn(reply)
        assert expected == brain.session.consent or any(e.get("case") == expected for e in events)
        await brain.abandon("test ended")
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert record["consent"] != "given" and verify_record(record)

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["construction", "silent"])
def test_no_phone_greeting_seals_once_and_releases_the_carrier(monkeypatch, failure):
    class LocalSpeech(FrameProcessor):
        Settings = SimpleNamespace

        def __init__(self, **kwargs):
            super().__init__()
            if failure == "construction":
                raise RuntimeError("testPrivateMarker")

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if not isinstance(frame, TTSSpeakFrame):
                await self.push_frame(frame, direction)

    async def run():
        events = []
        hangup = AsyncMock()
        socket = SimpleNamespace(
            headers={}, client_state=WebSocketState.CONNECTED, application_state=WebSocketState.CONNECTED,
            close=AsyncMock(), send_text=AsyncMock(), send_bytes=AsyncMock(), receive=asyncio.Queue().get,
        )
        session = make_session(lang="en", synthetic=True)
        monkeypatch.setattr(voice, "make_session", lambda *args, **kwargs: session)
        monkeypatch.setattr(voice, "SarvamSTTService", LocalSpeech)
        monkeypatch.setattr(voice, "SarvamTTSService", LocalSpeech)
        monkeypatch.setattr(voice, "PHONE_AUDIO_TIMEOUT", 0.15)
        monkeypatch.setattr(TwilioFrameSerializer, "_hang_up_call", hangup)
        task = asyncio.create_task(voice.run_phone_session(
            socket, lang="en", stream_sid="MZ_example", call_sid="CA_example", sarvam_key="synthetic",
            account_sid="AC_example", auth_token="synthetic", publish=events.append, time_limit=30,
        ))
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=4)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        hangup.assert_awaited_once()
        socket.close.assert_awaited_once()
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert verify_record(record) and record["consent"] == "incomplete"
        assert sum(e.get("case") == "CALLBACK" for e in events) == 1
        assert sum(e.get("case") == "VOICE_UNAVAILABLE" for e in events) == 1
        assert "testPrivateMarker" not in str(events)

    asyncio.run(run())
