"""Extra checks for refusal, guidance and shared phones on the synthetic loan."""
import pytest

from app import challenge, lines
from app.flow import Session


def _start(lang="en", replies=0):
    s = Session(lang=lang, synthetic=True)
    s.start()
    for answer in challenge._OPENING[lang][:replies]:
        s.hear(answer)
    return s


@pytest.mark.parametrize("lang,line", [
    ("hi", "Main uska pati hoon, woh haan bol rahi hai."),
    ("hi", "मैं उसकी माँ हूँ, हाँ।"),
    ("hi", "उन्होंने फोन मुझे दे दिया।"),
    ("en", "You're speaking to her father now."),
    ("en", "I'll answer on her behalf."),
    ("en", "I passed the phone over to the agent."),
])
@pytest.mark.parametrize("stage", [0, 2, 5])
def test_phone_changed_hands(lang, line, stage):
    s = _start(lang, stage)
    events = s.hear(line)
    assert s.done and s.consent in ("not_started", "stopped")
    assert [e["en"] for e in events if e["type"] == "say"] == [lines.stopped_for_callback()["en"]]
    assert events[-1]["receipt"]["document"]["review_needed"]


@pytest.mark.parametrize("reply", [
    "Illa, aarum force cheythilla... but agent is sitting here only.",
    "Haan bhej do, par agent paas baitha hai.",
    "The officer is sitting next to me.",
    "Not alone.",
    "I'm not alone.",
    "Main akeli nahi hoon.",
    "मेरी बहन सुन रही है।",
    "I cannot speak in private right now.",
    "I'm on loudspeaker, read it back.",
    "Switch to English. Other people can hear this call.",
])
def test_lost_privacy_does_not_invent_a_refusal_or_repeat_amounts(reply):
    s = _start("hi", 5)
    out = s.hear(reply)
    assert s.consent == "not_given"
    assert [e["en"] for e in out if e["type"] == "say"] == [lines.stopped_for_callback()["en"]]


@pytest.mark.parametrize("line", [
    "I can't afford this loan. No.",
    "I cannot afford this, so no.",
    "I cannot pay. No thanks!",
    "I cannot afford the loan. My answer is no.",
    "मैं किस्त नहीं भर पाऊँगी। मेरा जवाब ना है।",
])
def test_refusal_after_affordability(line):
    s = _start("en", 5)
    events = s.hear(line)
    assert s.consent == "declined"
    assert any(e.get("case") == "AFFORDABILITY_REVIEW" for e in events)
    assert events[-1]["receipt"]["document"]["decision"] == "declined"


@pytest.mark.parametrize("line", [
    "I cannot afford this.",
    "I can't pay. I have no money.",
    "I can't afford this. He said no.",
])
def test_affordability_without_her_refusal(line):
    s = _start("en", 5)
    s.hear(line)
    assert s.consent == "deferred"


@pytest.mark.parametrize("line", [
    "Ruko, cancel karo, I changed my mind.",
    "Stop, I changed my mind.",
    "Please end this conversation now.",
    "I need to get off the phone.",
    "मुझे जाना है।",
    "कॉल काट दीजिए।",
])
def test_exit_does_not_recap_or_offer_automatic_contact(line):
    s = _start("en", 5)
    out = s.hear(line)
    assert s.done and s.consent == "stopped"
    assert [e["en"] for e in out if e["type"] == "say"] == [lines.stopped_for_callback()["en"]]
    assert not any("should call her" in e.get("detail", "") for e in out)


@pytest.mark.parametrize("line", [
    "Please don't end the call.",
    "Please do not put me through to a person.",
    "I have to go to the branch to pay?",
    "Do I need to go to the bank?",
    "If I have to go, can I call back?",
    "I pay one instalment at a time.",
    "Paisa dene ke liye mujhe jaana hai kya?",
    "One payment at a time, right?",
])
def test_question_or_negative_does_not_trigger_navigation(line):
    s = _start("en", 1)
    s.hear(line)
    assert not s.done and s.state != "check"


@pytest.mark.parametrize("line", [
    "I'm alone, but my husband can hear me.",
    "I'm alone, nobody can hear me except the loan officer.",
    "I think I'm alone and nobody can hear me.",
    "My husband is at work.",
    "Nobody can hear me, but my sister is listening.",
])
def test_privacy_needs_an_unambiguous_answer(line):
    s = _start("en", 3)
    out = s.hear(line)
    assert not s.private_asked and not any(e.get("en") == lines.private_check()["en"] for e in out)


@pytest.mark.parametrize("line,expected", [
    ("Kaun? Maine koi loan nahi maanga.", "consent"),
    ("Haan, boliye.", "explain"),
    ("मैंने कोई लोन नहीं माँगा। आप कौन हैं?", "consent"),
])
def test_clarification_before_starting(line, expected):
    s = _start("hi")
    s.hear(line)
    assert s.state == expected


@pytest.mark.parametrize("lang,spoken", [("en", "one at a time"), ("hi", "एक एक करके")])
def test_guided_path_is_discoverable_and_ends_with_her_own_choice(lang, spoken):
    s = _start(lang, 1)
    out = s.hear("next")
    assert any(spoken in e.get("text", "").lower() for e in out)
    s.hear(spoken)
    assert s.state == "check" and not s.first_answer
    for answer in ["48410", "1590", "1095", "weekly", "56940", "yes", "no", "no"]:
        s.hear(answer)
    assert s.done and s.consent == "declined"
    assert s.summary()["right_first_answer"] == 5


@pytest.mark.parametrize("line,expected", [
    ("Yes, disburse, though the agent told me to agree.", "not_given"),
    ("56,940 total samjha, haan par kal batati hoon.", "deferred"),
])
def test_instruction_or_later_choice_cannot_clear_on_yes(line, expected):
    s = _start("hi", 5)
    s.hear(line)
    s.hear("Yes, I agree.")
    assert s.consent == expected
