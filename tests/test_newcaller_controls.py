"""Voice navigation after a change of mind or a change of setting."""
import pytest

from app import challenge, lines
from app.flow import Session


def _start(turns):
    s = Session(lang="en", synthetic=True)
    s.start()
    for reply in challenge._OPENING["en"][:turns]:
        s.hear(reply)
    return s


@pytest.mark.parametrize("instruction", [
    "Can we do this one question at a time?",
    "Let's do one at a time.",
    "Ask one at a time.",
    "Step by step please.",
    "ek ek kar ke puchho",
    "एक-एक सवाल पूछिए।",
    "1 1 करके",
])
def test_spoken_guidance_variants(instruction):
    s = _start(1)
    s.hear(instruction)
    assert s.state == "check" and s.target == "cash_in_hand"
    assert not s.first_answer and not s.questions
    events = s.hear(instruction)
    assert any(e.get("en") == lines.PROBE["cash_in_hand"]["en"] for e in events)
    assert not any(s.rounds.values()) and not s.first_answer


@pytest.mark.parametrize("reply,decision", [
    ("No. Please end the call.", "declined"),
    ("No, stop.", "declined"),
    ("I will not take this loan, please stop.", "declined"),
    ("Yes, please stop now.", "stopped"),
    ("Yes, end the call.", "stopped"),
    ("Yes, I agree, but stop.", "stopped"),
    ("Can you end this call now please?", "stopped"),
])
def test_stop_is_immediate_even_when_other_words_are_present(reply, decision):
    s = _start(5)
    out = s.hear(reply)
    assert s.consent == decision and s.done
    assert [e["en"] for e in out if e["type"] == "say"] == [lines.stopped_for_callback()["en"]]
    assert out[-1]["receipt"]["document"]["decision"] == decision


@pytest.mark.parametrize("reply", [
    "Read it again, someone is in the room.",
    "Someone just came in.",
    "My sister is in the room.",
    "Mera pati mere paas hai.",
    "मेरा पति मेरे साथ बैठा है।",
])
def test_new_listener_just_before_recap(reply):
    s = _start(5)
    out = s.hear(reply)
    assert s.consent == "not_given"
    assert [e["en"] for e in out if e["type"] == "say"] == [lines.stopped_for_callback()["en"]]


@pytest.mark.parametrize("reply", ["Later", "Baad mein", "बाद में।"])
def test_start_can_wait(reply):
    s = _start(0)
    s.hear(reply)
    assert s.consent == "later"


@pytest.mark.parametrize("reply", [
    "I'm listening.",
    "I'm not on speaker. Please repeat.",
    "I can't speak English.",
    "Haan, speaker par nahi hai.",
    "What if I stop paying?",
    "Can you repeat the phone number?",
    "Could you tell me about the payments?",
])
def test_no_false_stop_while_explaining(reply):
    s = _start(1)
    s.hear(reply)
    assert not s.done


def test_refusal_after_hardship_without_a_punctuation_cue():
    s = _start(5)
    s.hear("I cannot afford it so no")
    assert s.consent == "declined"
