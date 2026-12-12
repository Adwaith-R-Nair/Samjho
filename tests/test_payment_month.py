"""Apply weekly numbers to a different month without recording an agreement or a score."""
import json

import pytest
from fastapi.testclient import TestClient

from app import guide, main, records
from app.loan import SAMPLE_LOAN, SECOND_LOAN


@pytest.mark.parametrize("loan,first,budget,left,short", [
    (SAMPLE_LOAN, 4, 4500, 120, 975),
    (SECOND_LOAN, 5, 3000, 260, 425),
])
@pytest.mark.parametrize("lang,start,enough,low", [
    ("en", "Test me", "Enough", "short"),
    ("en", "Test me", "I have enough.", "I fall short."),
    ("en", "Test me", "Yes, I have enough.", "I will be short."),
    ("hi", "सवाल पूछो", "पूरे होंगे", "कम"),
    ("hi", "सवाल पूछो", "पूरे हैं", "कम पड़ेंगे"),
    ("hi", "sawal pucho", "kaafi hai", "kam hai"),
    ("ml", "ചോദ്യം ചോദിക്കൂ", "തികയും", "തികയില്ല"),
])
def test_changed_month_flips_the_answer(loan, first, budget, left, short, lang, start, enough, low):
    g = guide.Guide(loan, lang)
    g.start()
    question = g.hear(start)
    assert question[0]["month"] == {"due": first, "budget": budget, "stage": "first"}
    assert g.hear("repeat") == question
    assert g.nudge() == question
    second = g.hear(enough if first == 4 else low)
    assert second[0]["month"] == {"due": 9 - first, "budget": budget, "stage": "second",
                                "previous": first, "balance": left if first == 4 else -short,
                                "result": "matched"}
    assert g.hear("repeat") == second
    last = g.hear(low if first == 4 else enough)
    assert last[0]["month"] == {"due": 0, "budget": budget, "stage": "done",
                              "previous": 9 - first, "balance": -short if first == 4 else left,
                              "result": "matched"}
    assert not g.done and not records.overview(None)["rows"]
    assert "month" not in g.hear("enough")[0]


@pytest.mark.parametrize("response,expected", [
    ("short", "revisit"), ("It won't cover it.", "revisit"), ("कम", "revisit"),
    ("show me", "explained"), ("I don't know", "explained"), ("समझाओ", "explained"),
])
def test_teach_instead_of_treating_a_guess_as_understanding(response, expected):
    g = guide.Guide(SAMPLE_LOAN, "en")
    g.hear("test me")
    answer = g.hear(response)
    assert answer[0]["month"]["result"] == expected
    assert "one hundred" in answer[1]["en"] and "five" in answer[1]["en"]


@pytest.mark.parametrize("reply,want", [
    ("Stop", "stop"), ("മതി", "stop"), ("बस", "stop"), ("please stop", "stop"),
    ("I was threatened", "safety"), ("The agent asked for extra money", "safety"),
    ("the late fee?", "late"), ("how much cash?", "cash"), ("my pin is 12345678", "private"),
])
def test_interrupts_cancel_the_game(reply, want):
    g = guide.Guide(SAMPLE_LOAN, "en")
    g.hear("test me")
    answer = g.hear(reply)
    assert answer[0]["intent"] == want and "month" not in answer[0]
    assert "12345678" not in json.dumps(answer)
    if not g.done:
        assert "month" not in g.hear("short")[0]


@pytest.mark.parametrize("reply", ["yes", "I agree", "enough or short", "no", "probably", "enough if I skip food"])
def test_uncertain_speech_never_counts_as_a_prediction(reply):
    g = guide.Guide(SAMPLE_LOAN, "en")
    event = g.hear("test me")[0]
    assert event["month"]["stage"] == "first"
    result = g.hear(reply)[0]
    assert "result" not in result.get("month", {})


def test_text_and_mic_agree_and_no_free_form_figures_can_be_injected():
    g = guide.Guide(SAMPLE_LOAN, "en")
    client = TestClient(main.app)
    body = {"loan": SAMPLE_LOAN.loan_id, "lang": "en"}
    for stage, question in [(None, "test me"), ("first", "short"), ("second", "short")]:
        data = client.post("/api/guide", json={**body, "month_stage": stage, "question": question}).json()
        assert data["events"] == g.hear(question)
        assert data["audio"] == "/static/spoken/" + guide.clip_name("en", data["events"][-1]["text"])
    assert client.post("/api/guide", json={**body, "month_stage": "done", "question": "yes"}).status_code == 422
    assert not records.overview(None)["rows"]


def test_a_misheard_response_is_retried_without_credit():
    g = guide.Guide(SAMPLE_LOAN, "en")
    g.hear("test me")
    g.hear("I have enough")
    unanswered = g.hear("Sure")[0]["month"]
    assert unanswered["stage"] == "second" and "result" not in unanswered
    assert g.hear("I fall short")[0]["month"]["result"] == "matched"


@pytest.mark.parametrize("line,topic", [("I feel worried", "unknown"), ("I need feedback", "unknown"),
                                         ("What are the fees?", "cash"), ("processing fee", "cash")])
def test_fee_word_boundary(line, topic):
    assert guide.intent(line) == topic
