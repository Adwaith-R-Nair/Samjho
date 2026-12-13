"""The borrower can ask why a figure differs without accidentally answering a check."""
from dataclasses import replace

import pytest

from app import answer, guide
from app.flow import Session
from app.loan import SAMPLE_LOAN, SECOND_LOAN
from app.malayalam import MalayalamSession
from app.numwords import rupees_en, rupees_hi


def conversation(state, loan=SAMPLE_LOAN):
    s = Session(loan, "en", synthetic=True)
    s.start()
    s.hear("yes")
    if state != "explain":
        s.hear("next")
    if state == "check":
        s.hear(f"{loan.cash_in_hand} in hand")
    assert s.state == state
    return s


def spoken(events):
    return " ".join(e["en"] for e in events if e["type"] == "say")


@pytest.mark.parametrize("state", ["explain", "teachback", "check"])
@pytest.mark.parametrize("question", [
    "What is the reason for the additional ₹6,490?",
    "Why am I paying an extra six thousand four hundred and ninety",
    "Why do I pay 6490 extra?",
    "ये 6490 रुपये और क्यों देने हैं?",
    "अतिरिक्त ६४९० रुपये क्यों दे रही हूँ",
    "6490 rupaye extra kyu dena hai",
    "What is 6940?", "What is the difference of 8530?",
])
def test_cost_question_returns_to_the_same_prompt(state, question):
    s = conversation(state)
    before = (s.state, s.target, dict(s.rounds), dict(s.verdicts))
    reply = spoken(s.hear(question))
    assert all(x in reply for x in ("6,940", "8,530", "1,590", "Interest", "56,940"))
    assert "6,490" not in reply and not s.questions
    assert before == (s.state, s.target, s.rounds, s.verdicts)


@pytest.mark.parametrize("loan", [
    SAMPLE_LOAN, SECOND_LOAN,
    replace(SAMPLE_LOAN, sanctioned=100000, processing_fee=2000, insurance=1200,
            instalment=2220, instalments=50, total_repayable=111000, apr_percent=32),
])
def test_both_comparisons_come_from_the_selected_statement(loan):
    line = answer.fixed_answer("What is the reason for the additional 6490?", loan)
    for value in (loan.total_repayable - loan.sanctioned, loan.total_repayable - loan.cash_in_hand,
                  loan.deductions, loan.cash_in_hand):
        assert rupees_en(value) in line["en"] and rupees_hi(value) in line["hi"]
    assert "Let’s check that figure" in line["en"]


@pytest.mark.parametrize("question", [
    "Why do banks charge interest?", "Why do I pay interest?", "How does interest work?",
    "what is interest", "ब्याज क्यों देना है", "byaj kya hai",
])
def test_interest_means_the_price_of_time(question):
    line = answer.fixed_answer(question, SAMPLE_LOAN)
    assert "over time" in line["en"] and "6,940" in line["en"]
    assert "ब्याज" in line["hi"] and "32.8" not in line["en"]


def test_upfront_gap_and_stated_apr_are_separate():
    line = answer.fixed_answer("Why is there a difference between 50000 and 48410?", SAMPLE_LOAN)
    assert "1,000" in line["en"] and "590" in line["en"] and "6,940" not in line["en"]
    rate = answer.fixed_answer("What is the interest rate?", SAMPLE_LOAN)
    assert "APR" in rate["en"] and "32.8" in rate["en"] and "separate interest rate" in rate["en"]


def test_new_answer_does_not_settle_a_penalty_or_payment_report():
    s = conversation("explain")
    s.hear("What extra interest if I miss a payment?")
    assert s.questions
    s.hear("The agent demanded 500 from me. Why pay 6940 extra?")
    assert s.extra_money_reported is True


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_malayalam_live_and_guide_share_the_same_cost_answer(loan):
    s = MalayalamSession(loan=loan, synthetic=True)
    s.start()
    s.hear("അതെ")
    assert "Interest" in spoken(s.hear("പലിശ എന്താണ്?"))
    assert not s.questions
    assert guide.intent("എന്തിനാണ് പലിശ?") == "borrowing_cost"
    assert "പലിശ" in guide.answer("borrowing_cost", loan)["ml"]


def test_unfamiliar_check_help_is_limited_and_cannot_supply_a_grade(monkeypatch):
    s = conversation("check")
    s.synthetic = False
    calls = []

    def classify(text, loan):
        calls.append(text)
        return answer._selected_answer('{"topic":"interest_reason"}', loan), "gemini"

    monkeypatch.setattr("app.flow.answer", classify)
    question = "What does the lender gain by waiting?"
    s.hear("What is my reference number 9876543210?")
    assert not calls
    for _ in range(2):
        assert "Interest" in spoken(s.hear(question))
    s.hear(question)
    assert calls == [question, question]
    assert s.questions and s.target == "deductions" and s.verdicts["deductions"].status == "grey"

def test_lender_does_not_match_the_hindi_word_for_delay():
    assert answer.fixed_answer("What does the lender gain by waiting?", SAMPLE_LOAN) is None
    assert "late" in answer.fixed_answer("der ho gayi to?", SAMPLE_LOAN)["en"]
