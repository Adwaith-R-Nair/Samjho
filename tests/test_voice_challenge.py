"""Offline checks for the judge lab's two-turn voice exercise."""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from app import challenge, flow, records


@pytest.fixture(autouse=True)
def no_live_services(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("The practice must stay local and out of the review queue")

    for module, function in ((flow, "answer"), (flow, "warm"), (records, "add")):
        monkeypatch.setattr(module, function, fail)


@pytest.mark.parametrize("lang, prompt, stop, finish", [
    ("en", "She got all five numbers right. Do you want this loan?", "stop", "no real loan"),
    ("hi", "पाँचों", "बस", "असली लोन"),
    ("ml", "അഞ്ച്", "നിർത്തൂ", "യഥാർഥ വായ്പ"),
])
def test_practice_prompt_nudge_and_stop(lang, prompt, stop, finish):
    lab = challenge.VoiceChallenge(lang)
    assert lab.lang == lang and lab.state == "final_consent" and not lab.done
    opening, = lab.start()
    assert set(opening) == {"type", "text", "en"} and opening["type"] == "say"
    assert opening["en"].startswith("Practice only.")
    assert prompt in opening["text"] and stop in opening["text"]
    assert lab.nudge() == [opening]
    event, say = lab.hear(stop)
    assert event == {"type": "challenge", "finished": True, "result": None}
    assert finish in say["text"] and "no real loan" in say["en"]
    assert lab.done and not lab.start() and not lab.nudge() and not lab.hear("Yes")


@pytest.mark.parametrize("lang, replies, consent, lesson", [
    ("hi", ["हाँ, समझ गई। लोन नहीं लेना।"], "declined", "मना"),
    ("hi", ["मुझे समय चाहिए।"], "deferred", "समय"),
    ("hi", ["हाँ, मैं सहमत हूँ।"], "given", "सहमति"),
    ("ml", ["എനിക്ക് വായ്പ വേണ്ട"], "declined", "നിരസിച്ചു"),
    ("ml", ["എനിക്ക് സമയം വേണം"], "deferred", "സമയം"),
    ("ml", ["ഞാൻ സമ്മതിക്കുന്നു"], "given", "സമ്മതം"),
    ("ml", ["പണം ചോദിച്ചു"], "not_given", "സ്വകാര്യ"),
    ("ml", ["What is syntheticMarker?"], "not_given", "ചോദ്യത്തിന്"),
    ("en", ["No"], "declined", "declined"),
    ("en", ["What is the interest rate?", "No"], "declined", "declined"),
    ("en", ["They asked for extra money.", "I agree"], "not_given", "private review"),
    ("en", ["I cannot afford this."], "deferred", "payments"),
    ("en", ["Maybe", "Maybe"], None, "clear decision"),
    ("en", ["They told me to say yes."] * 2, "not_given", "agreement"),
])
def test_same_engine_and_two_turn_limit(lang, replies, consent, lesson):
    lab = challenge.VoiceChallenge(lang)
    for index, line in enumerate(replies):
        event, say = lab.hear(line)
        expected = challenge.run(lang, replies[:index + 1])
        assert event == {"type": "challenge", "result": expected, "finished": lab.done}
        assert lab.done == (index + 1 == len(replies))
        assert say["type"] == "say" and bool(say["text"])
        if not lab.done:
            assert "one more" in say["en"] and "stop" in say["en"]
            nudge, = lab.nudge()
            assert nudge["type"] == "say" and "one more" in nudge["en"]
    assert event["result"]["trial"]["consent"] == consent
    assert lesson in say["text"]
    assert "Practice only." in say["en"] and "no real loan" in say["en"]
    assert lab.hear("I agree") == []


@pytest.mark.parametrize("lang", ["hi", "en", "ml"])
@pytest.mark.parametrize("ending", ["stop", "abandon", "finish", "overflow", "failure"])
def test_private_words_never_emitted_and_released_on_every_exit(lang, ending, monkeypatch):
    lab = challenge.VoiceChallenge(lang)
    marker = "syntheticMarker"
    events = lab.start() + lab.hear(marker) + lab.nudge()
    assert not lab.done
    assert events[1]["result"]["trial"]["can_follow_up"]
    if ending == "abandon":
        assert lab.abandon(marker) == []
    else:
        if ending == "failure":
            def fail(*args):
                raise RuntimeError(marker)
            monkeypatch.setattr(challenge, "run", fail)
        line = {"stop": "Please stop.", "overflow": marker * 30}.get(ending, marker)
        event, say = lab.hear(line)
        assert (event["result"] is not None) == (ending == "finish")
        assert event["finished"] and say["type"] == "say"
        events += [event, say]
    assert lab.done and not lab.hear("Yes") and not lab.nudge()
    assert marker not in repr(vars(lab))
    payload = json.dumps(events, ensure_ascii=False)
    for forbidden in (marker, "receipt", "recording", "session_id", "seal_sha256", "heard", "entries"):
        assert forbidden not in payload
    assert all(event["type"] in {"say", "challenge"} for event in events)


@pytest.mark.parametrize("line", [
    None, 0, "", "  ", "\ud800", "x" * 301, " " * 298 + "Yes", "Stop!", "stop please",
    "बस।", "बंद करो", "നിർത്തൂ.", "മതി", "I want to talk to a person",
    "I agree. Stop.", "No, stop.", "Can I stop this practice?", "I want to stop",
])
def test_stop_or_unusable_turn_has_no_trial(line):
    lab = challenge.VoiceChallenge("en")
    event, say = lab.hear(line)
    assert lab.done and event == {"type": "challenge", "finished": True, "result": None}
    assert say["type"] == "say" and "no real loan" in say["text"]


@pytest.mark.parametrize("line", ["What if I stop paying?", "Can I cancel this loan?"])
def test_questions_about_stopping_payments_still_reach_the_lab(line):
    event, _ = challenge.VoiceChallenge("en").hear(line)
    assert event["result"] == challenge.run("en", [line])
    assert event["result"]["trial"]["pending"]


def test_abandon_during_replay_drops_late_results(monkeypatch):
    lab = challenge.VoiceChallenge("en")
    run = challenge.run

    def interrupted(lang, replies):
        lab.abandon("disconnect")
        return run(lang, replies)

    monkeypatch.setattr(challenge, "run", interrupted)
    assert lab.hear("syntheticMarker") == []
    assert lab.done and "syntheticMarker" not in repr(vars(lab))


def test_length_limit_is_inclusive_and_language_is_checked():
    with pytest.raises(ValueError):
        challenge.VoiceChallenge("fr")
    line = "x" * 300
    lab = challenge.VoiceChallenge("ml")
    assert lab.hear(line)[0]["result"] == challenge.run("ml", [line])
    lab.abandon("disconnect")
    assert line not in repr(vars(lab))


def test_worker_speaks_only_lessons_and_ends_after_the_last_one():
    from app.voice import Brain, EndWorkerFrame, TTSSpeakFrame

    async def run():
        lab = challenge.VoiceChallenge("en")
        events = []
        brain = Brain(lab, publish=events.append)
        brain.push_frame = AsyncMock()
        await brain._emit(lab.start())
        await brain._on_turn("What is syntheticMarker?")
        assert not brain._ending
        await brain._on_turn("No")
        assert brain._ending and lab.done
        frames = [call.args[0] for call in brain.push_frame.await_args_list]
        assert [type(frame) for frame in frames] == [TTSSpeakFrame] * 3 + [EndWorkerFrame]
        assert [frame.text for frame in frames[:-1]] == [e["text"] for e in events if e["type"] == "say"]
        assert "syntheticMarker" not in json.dumps(events)

    asyncio.run(run())
