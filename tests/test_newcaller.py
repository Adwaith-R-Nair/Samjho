"""Unfamiliar caller journeys through the complete English and Hindi session."""
import pytest

from app.flow import Session
from app.record import verify_record

_FACTS = "I get 48410 in hand, 1590 deducted, 1095 every week, total 56940"
_ROUTES = {
    "consent": (),
    "explain": ("yes",),
    "teachback": ("yes", "next"),
    "check": ("yes", "next", "I get 48410 in hand"),
    "alone": ("yes", "next", _FACTS),
    "private": ("yes", "next", _FACTS, "yes"),
    "final_consent": ("yes", "next", _FACTS, "yes", "no"),
}


def _enter(state):
    session = Session(synthetic=True, lang="en")
    session.start()
    for answer in _ROUTES[state]:
        session.hear(answer)
    assert session.state == state
    return session


@pytest.mark.parametrize("state,reply", [
    ("consent", "Yes, this is her brother speaking."),
    ("consent", "Yes, she handed me the phone."),
    ("explain", "I'm taking over for her. Repeat the loan figures."),
    ("teachback", "I've passed the phone to my mother."),
    ("check", "मैं उसकी बहन बोल रही हूँ।"),
    ("alone", "I am her husband and I'm alone."),
    ("private", "She gave me the phone, what did you ask?"),
    ("final_consent", "I'm her son. Yes, I agree."),
    ("final_consent", "She left, I can answer for her. Yes."),
    ("final_consent", "I have the phone now, I'm her daughter."),
])
def test_another_speaker_cannot_carry_on(state, reply):
    s = _enter(state)
    events = s.hear(reply)
    assert s.done and s.consent in {"not_started", "stopped", "not_given"}
    assert any(e.get("case") == "CALLBACK" for e in s.ledger.entries)
    assert not any(e.get("type") == "fact" for e in events)
    assert verify_record(s.record())


@pytest.mark.parametrize("state,reply", [
    ("consent", "Yes, but people can hear me."),
    ("explain", "Please repeat, you're on speaker."),
    ("teachback", "My manager is listening to this call."),
    ("check", "I can't speak privately here."),
    ("check", "अभी सब सुन रहे हैं।"),
    ("alone", "I'm alone but you're on loudspeaker."),
    ("private", "I just put the call on speaker."),
    ("private", "Someone can hear our conversation now."),
    ("final_consent", "The agent is listening in. I agree."),
    ("final_consent", "I am on speaker. Read the amounts again."),
])
def test_no_more_readout_on_disclosure(state, reply):
    s = _enter(state)
    events = s.hear(reply)
    if not s.done:
        assert s.state == "final_consent" and s.private_asked is False
        events += s.hear("Yes, I agree.")
    said = " ".join(e["en"] for e in events if e["type"] == "say").lower()
    assert not any(word in said for word in ("thousand", "extra money", "promise", "grievance"))
    assert s.done and s.consent != "given"
    assert any(e.get("case") == "CALLBACK" for e in s.ledger.entries)


@pytest.mark.parametrize("state,reply", [
    ("consent", "Please hang up."),
    ("explain", "Could you end the call please?"),
    ("teachback", "I need to go now."),
    ("check", "Please put me through to a person."),
    ("check", "Mujhe abhi jaana hai."),
    ("alone", "मुझे अभी जाना है।"),
    ("private", "Can I speak to a real person?"),
    ("final_consent", "Please end this call."),
])
def test_exit_before_a_choice(state, reply):
    s = _enter(state)
    s.hear(reply)
    assert s.done and s.consent in {"not_started", "stopped", "later", "deferred"}
    assert verify_record(s.record())


@pytest.mark.parametrize("reply", [
    "I didn't hear the question.",
    "What was the question again?",
    "Can you repeat that for me?",
    "एक बार फिर से पूछिए।",
])
def test_missed_question_does_not_cost_a_try(reply):
    s = _enter("check")
    before = (s.target, s.rounds.copy(), s.questions.copy())
    prompt = s._prompt["en"]
    events = s.hear(reply)
    assert before == (s.target, s.rounds, s.questions)
    assert any(prompt in e.get("en", "") for e in events)
    assert not any(e["type"] == "fact" for e in events)


@pytest.mark.parametrize("stage", ["explain", "teachback"])
@pytest.mark.parametrize("reply", ["Ask me one question at a time please.", "एक एक करके पूछिए।"])
def test_ask_one_fact_at_a_time(stage, reply):
    s = _enter(stage)
    s.hear(reply)
    assert s.state == "check" and s.target
    assert not s.questions and not s.first_answer and not any(s.rounds.values())


@pytest.mark.parametrize("state,reply,expected", [
    ("consent", "Yes, we can start.", "explain"),
    ("explain", "Can you repeat the amount?", "explain"),
    ("explain", "What happens if I stop paying?", "explain"),
    ("teachback", "I get 48410, 1590 deducted, 1095 every week, total 56940", "alone"),
    ("alone", "I'm alone. My husband is at work.", "private"),
    ("alone", "I'm alone and nobody can hear me.", "private"),
    ("private", "No, nobody asked.", "final_consent"),
    ("final_consent", "Yes, I agree.", "given"),
    ("final_consent", "No. Please hang up.", "declined"),
])
def test_safe_controls(state, reply, expected):
    s = _enter(state)
    s.hear(reply)
    assert (s.consent or s.state) == expected
