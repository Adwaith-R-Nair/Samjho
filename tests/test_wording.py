"""Only sample terms are available in the explanation comparison. No borrower input."""

import pytest
from fastapi.testclient import TestClient

from app import guide, main, records
from app.loan import FACTS, SAMPLE_LOAN
from app.numwords import english_words, hindi_words


@pytest.mark.parametrize("reply", [
    "Why is my deposit short of 30000?",
    "Why is the payout short of 50000?",
    "How come the amount received is short of 50,000?",
])
def test_upfront_shortfall_is_not_a_late_payment(reply):
    from app.answer import fixed_answer
    from app.payment import unpriced_question

    assert not unpriced_question(reply)
    assert guide.intent(reply) == "cash"
    assert "48,410" in fixed_answer(reply, SAMPLE_LOAN)["en"]


@pytest.mark.parametrize("lang,word", [("en", english_words), ("hi", hindi_words)])
def test_wording_bank_is_public_fixed_and_has_two_distinct_versions(lang, word, monkeypatch):
    monkeypatch.setattr(records, "overview", lambda *a, **kw: pytest.fail("No access to the queue"))
    result = TestClient(main.app).get("/api/wording")
    assert result.status_code == 200
    data = result.json()
    assert set(data) == {"en", "hi"} and set(data[lang]) == set(FACTS)
    loan = SAMPLE_LOAN
    for fact, pair in data[lang].items():
        assert len(pair) == 2 and pair[0]["text"] != pair[1]["text"]
        for line in pair:
            assert set(line) == {"text", "audio"}
            if fact == "frequency":
                assert ("week" if lang == "en" else "हफ्त") in line["text"]
            else:
                amount = loan.total_repayable if fact == "total" else getattr(loan, fact)
                assert word(amount) in line["text"].lower()
            assert line["audio"] == "/static/spoken/" + guide.clip_name(lang, line["text"])


def test_offline_demo_never_exposes_live_case_data_or_submits_participant_results():
    client = TestClient(main.app)
    payload = client.get("/api/wording").json()
    assert client.post("/api/wording", json={"result": "wrong"}).status_code == 405
    assert payload == client.get("/api/wording?loan=untrusted").json()
    js = client.get("/static/pilot.js").text
    assert "innerHTML" not in js and "localStorage" not in js and "sessionStorage" not in js
    assert "https://" not in js
    assert "pilot.js" in client.get("/lender").text
    for bank in payload.values():
        for pair in bank.values():
            for example in pair:
                r = client.get(example["audio"])
                assert r.status_code == 200 and r.headers["content-type"].startswith("audio/")
