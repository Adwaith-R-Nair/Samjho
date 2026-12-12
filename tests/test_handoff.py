"""A practice handoff is a read-only decision check, never permission to contact someone."""
import json

import pytest
from fastapi.testclient import TestClient

from app import challenge, records
from app.main import app
from app.sessions import make_session


def finish(*replies, viewer="owner"):
    session = make_session(lang="en", synthetic=True)
    session.start()
    for line in (*challenge._OPENING["en"], *replies):
        if not session.done:
            session.hear(line)
    if not session.done:
        session.abandon("disconnect")
    rec = session.record()
    records.add(rec, viewer=viewer)
    return rec


@pytest.mark.parametrize(("replies", "step", "decision"), [
    (("I agree",), "file", "YES"),
    (("No",), "close", "NO"),
    (("I was told to say yes", "No"), "close", "NO"),
    (("I was told to say yes", "Later"), "wait", "LATER"),
    (("I need more time",), "wait", "LATER"),
    (("They asked for extra money", "No"), "protect", "NO"),
    (("They asked for extra money", "Later"), "protect", "LATER"),
    (("They asked for extra money",), "protect", "INCOMPLETE"),
    (("stop",), "stop", "STOPPED"),
    ((), "stop", "INCOMPLETE"),
    (("Can I have a copy in my language?", "I agree"), "clarify", "YES"),
])
def test_one_route_without_losing_choice(replies, step, decision):
    rec = finish(*replies)
    row = records.overview("owner")["rows"][0]
    assert row["decision"] == decision
    assert row["handoff"]["step"] == step
    assert row["handoff"]["contact"] is False
    assert (row["status"] == "Clear") == (step == "file")
    explanation = " ".join(row["flag_notes"] + [row["action"]]).lower()
    assert "callback" not in explanation
    if decision == "NO":
        assert "refusal" in row["action"]
    if decision == "LATER":
        assert "wait" in row["action"].lower()
    for choice in [step, "approve", "redial", "unknown"]:
        check = records.rehearse(rec["session_id"], "owner", row["seal"], choice)
        assert check["allowed"] == (choice == step)
        assert check["step"] == step and check["decision"] == decision
        assert "extra money" not in json.dumps(check)
    assert records.overview("owner")["rows"] == [row]
    assert records.verify(rec["session_id"], "owner")["valid"]


def test_stale_or_changed_record_never_recommends_a_step():
    rec = finish("I agree")
    sid = rec["session_id"]
    assert records.rehearse(sid, "other", rec["seal_sha256"][:16], "file") is None
    assert records.rehearse(sid, "owner", "0" * 16, "file") == {"valid": False}
    records._items[0]["record"]["consent"] = "declined"
    assert records.rehearse(sid, "owner", rec["seal_sha256"][:16], "file") == {"valid": False}


def test_browser_must_own_case_and_cannot_override_decision(monkeypatch):
    first, second = TestClient(app), TestClient(app)
    sid = first.post("/api/text/start", json={}).json()["session_id"]
    first.post("/api/text/end", json={"session_id": sid})
    row = first.get("/api/records").json()["rows"][0]
    url = f"/api/records/{sid}/handoff"
    body = {"seal": row["seal"], "step": "redial"}
    assert second.post(url, json=body).status_code == 404
    assert first.post(url, json={**body, "decision": "YES"}).status_code == 422
    assert first.post(url, json={**body, "step": "something"}).status_code == 422
    assert first.post(url, json={**body, "seal": "0" * 16}).status_code == 409
    assert first.post(url, json=body, headers={"Origin": "https://elsewhere.invalid"}).status_code == 403
    r = first.post(url, json=body)
    assert r.headers["Cache-Control"] == "no-store"
    assert r.json()["allowed"] is False
    assert first.post(url, json={**body, "step": "stop"}).json()["allowed"] is True
    monkeypatch.setenv("JUDGE_TOKEN", "synthetic-only")
    assert first.post(url, json=body).status_code == 403
    assert first.post(url, json=body, headers={"X-Samjho-Key": "synthetic-only"}).status_code == 200
