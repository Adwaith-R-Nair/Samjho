"""Unfamiliar questions may select a topic. All facts and replies come from the statement."""
import json
from types import SimpleNamespace

import pytest

from app import answer
from app.loan import SAMPLE_LOAN, SECOND_LOAN


@pytest.mark.parametrize("question", [
    "ऊपर के पैसे कहाँ से आ गए हैं?", "ये रुपये कहां से आए?", "अतिरिक्त रुपये कहाँ से आये?",
    "इतना क्यों चुकाना है मुझे?", "ज़्यादा क्यों देना है", "ज़्यादा क्यों लौटाऊँ", "ज्यादा क्यूं?",
    "इतना क्यों भरना है मुझे?", "Itna kyu bharna hoga?", "zyada kyon dena hai",
    "Where did that extra money come from?", "Why repay that much?",
])
@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_cost_followups_use_the_actual_schedule(question, loan, monkeypatch):
    monkeypatch.setattr(answer, "gemini_answer", lambda *a: pytest.fail("Unexpected model call"))
    result, source = answer.answer(question, loan)
    assert source == "fixed"
    assert f"{loan.instalments} weekly instalments of Rs {loan.instalment:,} make Rs {loan.total_repayable:,}" in result["en"]
    assert f"Rs {loan.total_repayable - loan.sanctioned:,} more than the Rs {loan.sanctioned:,}" in result["en"]
    assert result["hi"]


@pytest.mark.parametrize("body", [
    None, "", "not JSON", "[]", "null", "3", '{"topic":"unknown"}', '{"topic":"approve"}',
    '{"topic":["fee"]}', '[["topic","fee"]]', '{"topic":true}', '{"topic":"fee","topic":"cash_received"}',
    '{"topic":"repayment","en":"The total payable is 30000"}',
    '{"hi":"कुल 30000", "en":"You repay 30000"}', '{"topic":"weekly_payment"} trailing',
    '{"topic":"fee"}' + " " * 100,
])
def test_invalid_response_prose_and_field_swaps_are_rejected(body):
    assert answer._selected_answer(body, SECOND_LOAN) is None


@pytest.mark.parametrize("topic", answer._TOPICS)
@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_selected_topic_only_returns_the_app_template(topic, loan):
    result = answer._selected_answer(json.dumps({"topic": topic}), loan)
    assert result and result == answer.fixed_answer(answer._TOPICS[topic], loan)
    assert result["en"] and result["hi"]


def test_valid_sounding_number_is_never_copied_from_the_model(monkeypatch):
    requests = []

    def generate(**kwargs):
        requests.append(kwargs["contents"])
        return SimpleNamespace(text='{"topic":"repayment"}')

    monkeypatch.setattr(answer, "_client", lambda key: SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    line = answer._gemini_answer("Can you explain the difference?", SECOND_LOAN, "synthetic")
    assert line and "make Rs 34,250" in line["en"] and "Rs 30,000 loan" in line["en"]
    assert len(requests) == 1
    assert "30000" not in requests[0] and "34250" not in requests[0] and "insurance_cover" not in requests[0]


def test_unknown_topic_stays_open(monkeypatch):
    monkeypatch.setattr(answer, "load_settings", lambda: SimpleNamespace(google_api_key="synthetic"))
    monkeypatch.setattr(answer, "_client", lambda key: SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **kwargs: SimpleNamespace(text='{"topic":"unknown"}'))))
    assert answer.answer("Can you arrange transport?", SAMPLE_LOAN) == (None, "none")


@pytest.mark.parametrize("question,expected", [
    ("Where did this fee come from?", "processing fee"), ("Where did the insurance come from?", "insurance"),
    ("फ़ीस ज़्यादा क्यों है?", "processing fee"), ("बीमा ज़्यादा क्यों है?", "insurance"),
])
def test_named_cost_is_not_mistaken_for_schedule(question, expected):
    assert expected in answer.fixed_answer(question, SAMPLE_LOAN)["en"]


def test_nonfinancial_where_question_does_not_get_repayment():
    assert answer.fixed_answer("Where did this document come from?", SAMPLE_LOAN) is None
