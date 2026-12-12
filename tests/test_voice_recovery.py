"""Synthetic phone interruptions and missed speech. No live service or audio."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import (
    TTSSpeakFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection

from app.challenge import _OPENING
from app.flow import Session
from app.malayalam import MalayalamSession
from app.record import verify_record
from app.voice import Brain


def prepare(turns, lang="en"):
    events = []
    session = MalayalamSession(synthetic=True) if lang == "ml" else Session(lang=lang, synthetic=True)
    session.start()
    for text in _OPENING[lang][:turns]:
        session.hear(text)
    brain = Brain(session, publish=events.append, idle_secs=12)
    brain.push_frame = AsyncMock()
    return brain, events


async def interrupt(brain, text):
    # A second utterance cancelled the publisher while Session.hear kept working.
    task = asyncio.create_task(brain._on_turn(text))
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.wait_for(asyncio.shield(brain._work), 3)


@pytest.mark.parametrize("line", ["I'm not alone any more.", "Stop please.", "You have the wrong number."])
def test_recovered_turn_cannot_replay_a_private_question_to_another_listener(line):
    async def run():
        brain, events = prepare(3)
        assert brain.session.state == "alone"
        await interrupt(brain, "Yes, I'm alone.")
        assert brain.session.state == "private"
        await brain._on_turn(line)
        assert brain.session.consent != "given"
        spoken = [e["text"] for e in events if e["type"] == "say"]
        audio = [x.args[0].text for x in brain.push_frame.await_args_list if isinstance(x.args[0], TTSSpeakFrame)]
        assert spoken and audio
        assert "extra money" not in " ".join(spoken + audio)

    asyncio.run(run())


@pytest.mark.parametrize("reply", ["Yes.", "I agree.", "Haan ji.", "हाँ"])
def test_a_yes_before_the_decision_prompt_is_spoken_needs_a_fresh_answer(reply):
    async def run():
        brain, events = prepare(4)
        assert brain.session.state == "private"
        await interrupt(brain, "No.")
        assert brain.session.state == "final_consent"
        await brain._on_turn(reply)
        assert not brain.session.done and brain.session.consent is None
        assert any(e["type"] == "say" for e in events)
        await brain._on_turn("No.")
        assert brain.session.consent == "declined"

    asyncio.run(run())


@pytest.mark.parametrize("line", ["No, I refuse this loan.", "Someone asked for extra money."])
def test_new_refusal_and_report_still_survive_interruption(line):
    async def run():
        brain, events = prepare(4)
        await interrupt(brain, "No.")
        await brain._on_turn(line)
        assert brain.session.consent != "given"
        if line == "No, I refuse this loan.":
            assert brain.session.consent == "declined"
        else:
            assert any(e.get("case") == "HOLD_REVIEW" for e in events)

    asyncio.run(run())


@pytest.mark.parametrize("line", ["No.", "No, no one asked me for money."])
def test_cancelled_private_reply_cannot_shift_a_denial_into_the_loan_choice(line):
    async def run():
        brain, events = prepare(4)
        await interrupt(brain, "No.")
        await brain._on_turn(line)
        assert brain.session.state == "final_consent" and brain.session.consent is None
        assert not any(e["type"] == "record" for e in events)
        await brain._on_turn("No.")
        assert brain.session.consent == "declined"

    asyncio.run(run())


@pytest.mark.parametrize("ending", ["new turn", "drop"])
def test_interrupted_refusal_reaches_watcher_exactly_once(ending):
    async def run():
        brain, events = prepare(5)
        await interrupt(brain, "No.")
        assert brain.session.done
        if ending == "new turn":
            await brain._on_turn("Yes.")
        await brain.abandon("disconnect")
        await brain.abandon("disconnect")
        record, = [e["record"] for e in events if e["type"] == "record"]
        assert verify_record(record) and record["consent"] == "declined"
        assert not any(e["type"] == "say" for e in events)

    asyncio.run(run())


def test_phone_rearms_after_voice_without_words_and_cancels_on_new_speech():
    async def run():
        brain, events = prepare(5)
        brain.create_task = asyncio.create_task

        async def cancel(task):
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        brain.cancel_task = cancel
        await brain.process_frame(VADUserStoppedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        first = brain._idle_task
        assert first is not None
        await brain.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        assert first.cancelled() and not events
        await brain.process_frame(VADUserStoppedSpeakingFrame(), FrameDirection.DOWNSTREAM)
        second = brain._idle_task
        assert second is not None and second is not first
        await brain._on_turn("No.")
        assert second.cancelled() and brain.session.consent == "declined"

    asyncio.run(run())


@pytest.mark.parametrize("lang,reply", [
    ("en", "No."), ("en", "Yes."), ("hi", "नहीं"), ("hi", "हाँ जी"), ("hi", "nahi ji"),
    ("ml", "ഇല്ല"), ("ml", "അതെ"),
])
def test_a_short_reply_cannot_complete_an_unspoken_private_check(lang, reply):
    async def run():
        brain, events = prepare(-2, lang)
        await interrupt(brain, _OPENING[lang][-2])
        assert brain.session.state == "private"
        await brain._on_turn(reply)
        assert brain.session.state == "alone" and not brain.session.private_asked
        assert brain.session.extra_money_reported is None
        assert any(e["type"] == "say" and "alone" in e["en"] for e in events)
        assert all("extra money" not in e.get("en", "") for e in events)
        await brain._on_turn(_OPENING[lang][-2])
        assert brain.session.state == "private"

    asyncio.run(run())


@pytest.mark.parametrize("lang", ["hi", "en", "ml"])
def test_a_yes_to_the_last_fact_does_not_confirm_privacy(lang):
    async def run():
        brain, events = prepare(-3, lang)
        await interrupt(brain, _OPENING[lang][-3])
        assert brain.session.state == "alone"
        await brain._on_turn(_OPENING[lang][0])
        assert brain.session.state == "alone" and not brain.session.private_asked
        assert all("extra money" not in e.get("en", "") for e in events)

    asyncio.run(run())


def test_malayalam_needs_a_new_decision_after_a_missed_prompt():
    async def run():
        brain, events = prepare(-1, "ml")
        await interrupt(brain, _OPENING["ml"][-1])
        await brain._on_turn("ഞാൻ സമ്മതിക്കുന്നു")
        assert brain.session.state == "final_consent" and brain.session.consent is None
        await brain._on_turn("എനിക്ക് വായ്പ വേണ്ട")
        assert brain.session.consent == "declined"
        assert len([e for e in events if e["type"] == "record"]) == 1

    asyncio.run(run())


@pytest.mark.parametrize("lang,report", [
    ("en", "An agent asked for extra money."), ("hi", "अलग से पैसे माँगे"), ("ml", "പണം ചോദിച്ചു"),
])
def test_an_explicit_report_is_preserved_after_a_missed_private_question(lang, report):
    async def run():
        brain, events = prepare(-2, lang)
        await interrupt(brain, _OPENING[lang][-2])
        await brain._on_turn(report)
        assert any(e.get("case") == "HOLD_REVIEW" for e in events)
        assert brain.session.consent != "given"

    asyncio.run(run())
