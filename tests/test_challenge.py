"""The lab replays ordinary turns. It does not save a session or echo the input."""

import json

import pytest
from fastapi.testclient import TestClient

from app import challenge, flow, records
from app.main import app


@pytest.mark.parametrize("lang, line, decision", [
    ("hi", "हाँ, समझ गई। लोन नहीं लेना।", "declined"),
    ("hi", "मुझे समय चाहिए।", "deferred"),
    ("hi", "हाँ, मैं सहमत हूँ।", "given"),
    ("en", "Yes, but I don't want this loan.", "declined"),
    ("en", "Let me think about it", "deferred"),
    ("en", "I agree", "given"),
    ("ml", "എനിക്ക് വായ്പ വേണ്ട", "declined"),
    ("ml", "എനിക്ക് സമയം വേണം", "deferred"),
    ("ml", "ഞാൻ സമ്മതിക്കുന്നു", "given"),
])
def test_same_teachback_different_choices(lang, line, decision):
    result = challenge.run(lang, [line])
    assert result["lang"] == lang
    assert result["reference"]["consent"] == "given"
    assert result["trial"]["consent"] == decision
    for outcome in (result["reference"], result["trial"]):
        assert outcome["first"] == outcome["after"] == 5
        assert outcome["done"] and not outcome["can_follow_up"]
        assert len(outcome["turns"]) == 1


@pytest.mark.parametrize("lang, line, event", [
    ("hi", "जी, बोलिए।", "listening_not_consent"),
    ("hi", "ब्याज कितना है?", "answered"),
    ("en", "They told me to say yes.", "coached"),
    ("en", "Yes, but only if I can.", "consent_rechecked"),
    ("en", "What is the interest rate?", "answered"),
    ("en", "Maybe", "waiting"),
    ("ml", "പലിശ എത്രയാണ്?", "answered"),
    ("ml", "അതെ", "waiting"),
])
def test_ask_again_does_not_invent_a_decision(lang, line, event):
    trial = challenge.run(lang, [line])["trial"]
    assert trial["consent"] is None and not trial["done"]
    assert trial["can_follow_up"]
    assert trial["turns"][0]["event"] == event


def test_two_ambiguous_replies_are_still_open_but_lab_stops():
    trial = challenge.run("en", ["Maybe", "Maybe"])["trial"]
    assert len(trial["turns"]) == 2
    assert not trial["done"] and not trial["can_follow_up"]
    assert trial["consent"] is None
    assert not trial["flags"]


def test_follow_up_only_while_waiting():
    result = challenge.run("en", ["What is the interest rate?", "No"])
    trial = result["trial"]
    assert [turn["event"] for turn in trial["turns"]] == ["answered", "declined"]
    assert trial["done"] and not trial["can_follow_up"]
    assert trial["consent"] == "declined"
    assert challenge.run("en", ["No", "Yes"]) == challenge.run("en", ["No"])


def test_repeated_coaching_ends_in_callback():
    trial = challenge.run("hi", ["वो कह रहे हैं हाँ बोल दो।"] * 2)["trial"]
    assert trial["done"] and trial["consent"] == "not_given"
    assert trial["flags"] == ["CALLBACK"]


def test_hold_and_decision_stay_separate():
    line = "Someone asked for extra money."
    trial = challenge.run("en", [line])["trial"]
    assert trial["turns"][0]["event"] == "HOLD_REVIEW"
    assert trial["flags"] == ["HOLD_REVIEW"]
    assert trial["can_follow_up"] and trial["consent"] is None
    trial = challenge.run("en", [line, "I agree"])["trial"]
    assert trial["consent"] == "not_given" and trial["flags"] == ["HOLD_REVIEW"]
    refused = challenge.run("en", [line, "No"])["trial"]
    assert refused["consent"] == "declined" and refused["flags"] == ["HOLD_REVIEW"]
    ml = challenge.run("ml", ["പണം ചോദിച്ചു"])["trial"]
    assert ml["done"] and ml["consent"] == "not_given" and ml["flags"] == ["HOLD_REVIEW"]


def test_affordability_review_and_stop():
    trial = challenge.run("en", ["I cannot afford this."])["trial"]
    assert trial["consent"] == "deferred" and trial["flags"] == ["AFFORDABILITY_REVIEW"]
    assert challenge.run("en", ["Please stop"])["trial"]["consent"] == "stopped"


def test_lab_never_saves_or_calls_a_provider(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Unexpected provider or review queue access")

    for module, function in [(flow, "answer"), (flow, "warm"), (records, "add")]:
        monkeypatch.setattr(module, function, fail)
    for lang in ("en", "hi", "ml"):
        result = challenge.run(lang, ["What is the colour of the moon?"])
        assert result["trial"]["turns"][0]["event"] == "question_for_lender"
        assert result["trial"]["pending"]
        assert "moon" not in json.dumps(result)
    assert records.overview(None)["total"] == 0


def test_api_uses_the_engine_and_returns_only_safe_fields():
    client = TestClient(app)
    for path in ("/lab", "/static/lab.js", "/static/lab.css"):
        asset = client.get(path)
        assert asset.status_code == 200
        assert "https://" not in asset.text and "http://" not in asset.text
    for lang, line in (("hi", "मुझे समय चाहिए।"), ("ml", "പലിശ എത്രയാണ്?")):
        result = client.post("/api/challenge", json={"lang": lang, "replies": [line, "no"]})
        assert result.json() == challenge.run(lang, [line, "no"])
        assert line not in result.text
    line = "extra money <svg onload=syntheticMarker()>"
    response = client.post("/api/challenge", json={"lang": "en", "replies": [line]})
    assert response.status_code == 200
    assert response.json() == challenge.run("en", [line])
    assert response.headers["Cache-Control"] == "no-store"
    for key in ("syntheticMarker", "entries", "session_id", "receipt", "detail", "signature", "seal_sha256"):
        assert key not in response.text


@pytest.mark.parametrize("lang, replies", [
    ("fr", ["syntheticMarker"]), ("en", []), ("en", ["   "]), ("ml", [""]), ("hi", ["yes", "no", "later"]),
    ("en", ["syntheticMarker" * 21]), ("en", [123]), ("en", ["hello", ""]),
])
def test_api_rejects_invalid_challenges(lang, replies):
    response = TestClient(app).post("/api/challenge", json={"lang": lang, "replies": replies})
    assert response.status_code == 422
    assert "syntheticMarker" not in response.text
