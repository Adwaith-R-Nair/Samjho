"""Synthetic attempts to claim credit without giving a clear answer."""
import pytest

from app.flow import Session
from app.grade import grade
from app.loan import SAMPLE_LOAN


def at_check(target):
    s = Session(lang="en")
    s.start()
    s.hear("yes")
    s.hear("next")
    facts = {
        "cash_in_hand": "48410 in hand",
        "deductions": "1590 fee",
        "instalment": "1095 instalment",
        "frequency": "weekly",
        "total": "56940 total"
    }
    s.hear(", ".join(value for name, value in facts.items() if name != target))
    assert s.target == target
    return s


@pytest.mark.parametrize("text,target", [
    ("48410 50000", "cash_in_hand"), ("50000 48410", "cash_in_hand"), ("1095 ya 1590", "instalment"),
    ("1095 or 1200", "instalment"), ("1095 या 1590", "instalment"),
])
def test_two_different_amounts_in_one_breath_are_asked_again(text, target):
    s = at_check(target)
    s.hear(text)
    assert s.target == target and s.verdicts[target].status == "amber"


@pytest.mark.parametrize("text,target", [
    ("kya 48410 milenge?", "cash_in_hand"), ("क्या 48410 मिलेंगे", "cash_in_hand"),
    ("har hafte ya har mahine?", "frequency"), ("weekly or monthly?", "frequency"),
    ("Will I pay 1095?", "instalment"),
])
def test_a_question_holding_the_right_number_is_asked_again_not_passed(text, target):
    s = at_check(target)
    s.hear(text)
    assert s.target == target and target not in s.first_answer and s.rounds[target] == 0


@pytest.mark.parametrize("text", ["har hafte ya har mahine", "weekly or monthly", "हर हफ्ते या हर महीने"])
def test_repeating_both_schedule_options_is_not_an_answer(text):
    assert grade(text, SAMPLE_LOAN, "frequency")["frequency"].status != "green"


def test_a_week_word_in_passing_does_not_pass_the_schedule():
    got = grade("agle hafte tak 48410 mil jayenge", SAMPLE_LOAN, "cash_in_hand")
    assert "frequency" not in got and got["cash_in_hand"].status == "green"
    assert grade("har hafte 1095", SAMPLE_LOAN, "instalment")["frequency"].status == "green"


def test_two_unlabelled_amounts_in_teachback_need_context():
    assert not grade("48410 aur 56940, bas itna yaad hai", SAMPLE_LOAN)
    assert grade("48410", SAMPLE_LOAN, "cash_in_hand")["cash_in_hand"].status == "green"


def test_a_filler_does_not_spend_a_repair_round():
    s = at_check("cash_in_hand")
    for text in ("ek minute", "haan bolo", "hello"):
        s.hear(text)
        assert s.rounds["cash_in_hand"] == 0 and "cash_in_hand" not in s.first_answer
    assert s.verdicts["cash_in_hand"].status == "grey"
    assert any(e.get("case") == "CALLBACK" for e in s.ledger.entries)


def test_a_pause_between_a_mistake_and_a_correction_preserves_the_evidence():
    s = at_check("cash_in_hand")
    s.hear("50000")
    s.hear("hello")
    assert s.rounds[s.target] == 1 and s.verdicts[s.target].said == 50000
    s.hear("48410")
    assert s.verdicts["cash_in_hand"].status == "green" and s.first_answer["cash_in_hand"] == "red"


@pytest.mark.parametrize("text,target,amount", [
    ("56. 940.", "total", 56940), ("48. 410", "cash_in_hand", 48410),
    ("four eight four one zero", "cash_in_hand", 48410), ("1 0 9 5", "instalment", 1095),
    ("ek shunya nau paanch", "instalment", 1095), ("एक शून्य नौ पाँच", "instalment", 1095),
    ("pachaas hazaar se dedh hazaar kam", "cash_in_hand", 48500),
    ("पचास हज़ार से डेढ़ हज़ार कम", "cash_in_hand", 48500),
])
def test_spoken_amount_formats(text, target, amount):
    got = grade(text, SAMPLE_LOAN, target)[target]
    assert got.status == "green" and got.said == amount and got.quote == text


@pytest.mark.parametrize("text", ["48, 410", "48. 410 or 50000", "five eight four one zero", "50000 se 500 kam"])
def test_ambiguous_or_wrong_amount_is_not_rounded_to_truth(text):
    assert grade(text, SAMPLE_LOAN, "cash_in_hand")["cash_in_hand"].status != "green"
