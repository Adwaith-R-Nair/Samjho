"""Reject disowned numbers and wrong roles, including correct-looking amounts."""
import pytest

from app.grade import grade
from app.loan import LOANS, SAMPLE_LOAN

AMOUNTS = {"cash_in_hand": 48410, "instalment": 1095, "deductions": 1590, "total": 56940}


@pytest.mark.parametrize("target,amount", AMOUNTS.items())
@pytest.mark.parametrize("prefix", ["not ", "it isn't ", "I don't think it's ", "not Rs. ", "not ₹", "never "])
def test_disowned_amount_cannot_pass(prefix, target, amount):
    assert grade(f"{prefix}{amount}", SAMPLE_LOAN, target)[target].status != "green"


@pytest.mark.parametrize("target,answer", [
    ("cash_in_hand", "I repay 48410"),
    ("cash_in_hand", "the total is 48410"),
    ("cash_in_hand", "कुल वापस 48410"),
    ("total", "I get 56940 in hand"),
    ("deductions", "my instalment is 1590"),
    ("instalment", "they deduct 1095"),
    ("cash_in_hand", "I will not receive 48410 in hand"),
    ("total", "I won't repay 56940"),
    ("instalment", "I do not pay 1095 each week"),
    ("deductions", "they don't deduct 1590"),
])
def test_wrong_role_or_negative_verb_never_answers_target(target, answer):
    assert grade(answer, SAMPLE_LOAN, target)[target].status != "green"


@pytest.mark.parametrize("answer", [
    "not 50000 but 48410", "50000 nahi, 48410", "No, 48410", "48410, not 50000",
    "I get 48410 in hand, not 50000", "not ₹50,000. ₹48,410 in hand",
])
def test_real_corrections_still_pass(answer):
    assert grade(answer, SAMPLE_LOAN, "cash_in_hand")["cash_in_hand"].status == "green"


@pytest.mark.parametrize("loan", LOANS.values())
def test_negation_is_local_to_its_own_clause(loan):
    answer = (f"cash in hand is not {loan.cash_in_hand}, {loan.deductions} deducted, "
              f"{loan.instalment} weekly, total {loan.total_repayable}")
    result = grade(answer, loan)
    assert "cash_in_hand" not in result or result["cash_in_hand"].status != "green"
    assert all(result[k].status == "green" for k in ("deductions", "instalment", "frequency", "total"))
