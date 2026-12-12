"""The projector page and its APIs never need a real call."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_phone import call, env, fake, OWNER

client = TestClient(app)


def test_stage_page_is_served_without_keys():
    page = client.get("/stage")
    assert page.status_code == 200 and "Samjho" in page.text
    for url in ("/static/stage.js", "/static/stage.css"):
        assert client.get(url).status_code == 200


def test_stage_page_loads_nothing_from_outside():
    for file in ("stage.js", "stage.html", "stage.css"):
        text = (Path("web") / file).read_text(encoding="utf-8")
        assert "https://" not in text and "http://" not in text


def record_from(r):
    return next(e["record"] for e in r.json()["events"] if e["type"] == "record")


def test_sealed_record_verifies_and_edits_fail():
    sid = client.post("/api/text/start", json={"lang": "en"}).json()["session_id"]
    for text in ["yes", "48410 in hand, 1590 fee, 1095 every week, 56940 total", "yes", "no", "no"]:
        r = client.post("/api/text/say", json={"session_id": sid, "text": text})
    rec = record_from(r)
    assert rec["consent"] == "declined"
    assert client.post("/api/verify", json=rec).json() == {"valid": True}
    assert not client.post("/api/verify", json={**rec, "consent": "given"}).json()["valid"]
    next(e for e in rec["entries"] if e["kind"] == "heard")["text"] = "changed"
    assert not client.post("/api/verify", json=rec).json()["valid"]


@pytest.mark.parametrize("junk", [b"not-json", b"[]", b"{}", b'{"entries":"x","seal_sha256":1}', b'{"entries":[1,2]}'])
def test_verify_never_crashes_on_junk(junk):
    r = client.post("/api/verify", content=junk)
    assert r.status_code == 200 and r.json() == {"valid": False}


def test_verify_refuses_an_oversized_body():
    assert client.post("/api/verify", content=b" " * 600000).status_code == 413


def test_ending_a_typed_session_seals_it_incomplete_with_a_callback():
    sid = client.post("/api/text/start", json={}).json()["session_id"]
    r = client.post("/api/text/end", json={"session_id": sid})
    assert r.json()["done"] and any(e.get("case") == "CALLBACK" for e in r.json()["events"])
    rec = record_from(r)
    assert rec["consent"] == "incomplete" and client.post("/api/verify", json=rec).json()["valid"]
    assert client.post("/api/text/end", json={"session_id": sid}).json() == {"done": True, "events": []}
    assert client.post("/api/text/end", json={"session_id": "unknown"}).status_code == 404


def test_demo_alias_is_masked_and_requires_consent_and_access(env, fake):
    env.setenv("SUPERVISOR_PHONE_NUMBER", OWNER)
    assert call(client, phone="demo").status_code == 403
    env.setenv("JUDGE_TOKEN", "local-test")
    assert call(client, phone="demo", k="wrong").status_code == 403
    assert call(client, phone="demo", k="local-test", consent=False).status_code == 400
    assert not fake.twilio.made
    status = client.get("/api/status")
    assert OWNER not in status.text and status.json()["demo_phone"]["to"] == "+91XXXXXX0001"
    r = call(client, phone="demo", k="local-test")
    assert r.status_code == 200 and fake.twilio.made[0]["to"] == OWNER
    assert OWNER not in r.text and r.json()["to"] == "+91XXXXXX0001"


def test_demo_alias_needs_a_valid_configured_number(env, fake):
    env.setenv("JUDGE_TOKEN", "local-test")
    assert call(client, phone="demo", k="local-test").status_code == 503
    assert not fake.twilio.made


def test_example_is_a_real_sealed_synthetic_run(monkeypatch):
    def forbidden():
        pytest.fail("A synthetic run must not warm the external model")
    monkeypatch.setattr("app.flow.warm", forbidden)
    example = client.get("/api/example/informed_no?lang=en")
    assert example.status_code == 200
    data = example.json()
    assert data["label"] == "SYNTHETIC"
    rec = data["turns"][-1][-1]["record"]
    assert (rec["right_first_answer"], rec["right_after_samjho"], rec["consent"]) == (3, 5, "declined")
    assert client.post("/api/verify", json=rec).json()["valid"]
    assert client.get("/api/example/unknown").status_code == 404
