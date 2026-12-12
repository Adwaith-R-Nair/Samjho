"""A new contradiction must reopen an earlier correct answer before a choice."""
import pytest

from app import records
from app.flow import Session
from app.record import verify_record


def _last_question():
    session = Session(lang="en", synthetic=True)
    session.start()
    for text in ("yes", "one at a time", "48410", "1590", "1095", "weekly"):
        session.hear(text)
    assert session.state == "check" and session.target == "total"
    return session


@pytest.mark.parametrize("text,fact,fix", [
    ("56940 in total, I pay monthly", "frequency", "weekly"),
    ("I get 50000 in hand, total repayment is 56940", "cash_in_hand", "48410"),
    ("56940, I pay 500 every week", "instalment", "1095"),
    ("My deduction is 4500 and total is 56940", "deductions", "1590"),
])
def test_latest_conflicting_answer_requires_correction(text, fact, fix):
    s = _last_question()
    s.hear(text)
    assert s.state == "check" and s.target == fact
    assert s.verdicts[fact].status != "green"
    assert s.first_answer[fact] == "green"
    assert s.rounds[fact] == 1
    assert s.verdicts["total"].status == "green"
    for value in (fix, "yes", "no", "No, I do not want this loan"):
        s.hear(value)
    rec = s.record()
    assert verify_record(rec) and rec["right_after_samjho"] == 5
    assert rec["consent"] == "declined" and records.needs_review(rec)


@pytest.mark.parametrize("text", [
    "I get 48410 in hand, total repayment is 56940",
    "I pay 1095 each week, total 56940",
    "I pay monthly, no I mean weekly. Total 56940",
    "Rs 56940 over 52 weeks",
])
def test_same_or_self_corrected_fact_does_not_restart_teaching(text):
    s = _last_question()
    s.hear(text)
    assert s.state == "alone"
    assert not any(s.rounds.values())


def test_previous_conflict_cannot_silently_produce_clear_agreement():
    s = _last_question()
    s.hear("56940 in total, I pay monthly")
    for value in ("yes", "no", "I agree"):
        if not s.done:
            s.hear(value)
    if not s.done:
        s.abandon("test disconnect")
    assert records.needs_review(s.record())
