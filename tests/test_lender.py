"""Access, privacy, isolation and end-to-end triage for the demo review desk."""
import json

import pytest
from fastapi.testclient import TestClient

from app import examples, records
from app.flow import Session
from app.main import app
from app.record import verify_record


@pytest.mark.parametrize("script", ["deva", "roman"])
@pytest.mark.parametrize("scenario", list(examples.scenarios().values()), ids=lambda s: s["id"])
def test_synthetic_decisions_and_scores(scenario, script):
    record = examples.run(scenario, script=script)[-1][-1]["record"]
    assert verify_record(record)
    assert scenario["expect"] == {
        "consent": record["consent"], "first": record["right_first_answer"],
        "after": record["right_after_samjho"],
        "cases": [e["case"] for e in record["entries"] if e["kind"] == "case"],
    }


def test_queue_seeds_and_filters_without_disclosing_words():
    with TestClient(app) as client:
        assert client.get("/lender").status_code == 200
        data = client.get("/api/records").json()
        assert data["synthetic"] == data["total"] == 9 and data["live"] == 0
        assert all(row["label"] == "SYNTHETIC" for row in data["rows"])
        assert sum(row["status"] == "Clear" for row in data["rows"]) == 2
        row, = client.get("/api/records?case=HOLD_REVIEW").json()["rows"]
        assert row["decision"] == "NOT SEALED" and row["status"] == "Needs a person"
        assert row["flag_notes"] == ["Grievance officer only"]
        assert "her_words" not in json.dumps(data) and "entries" not in json.dumps(data)
        assert len(row["facts"]) == 5 and len(row["seal"]) == 16
        assert client.post("/api/records/" + row["session_id"] + "/verify").json()["valid"]


def test_live_record_only_reaches_its_own_browser_without_a_token():
    owner, other = TestClient(app), TestClient(app)
    sid = owner.post("/api/text/start", json={}).json()["session_id"]
    owner.post("/api/text/say", json={"session_id": sid, "text": "my private phrase"})
    owner.post("/api/text/end", json={"session_id": sid})
    r = owner.get("/api/records")
    assert "private phrase" not in r.text
    assert r.json()["live"] == 1
    row = r.json()["rows"][0]
    assert row["session_id"] == sid and row["label"] == "LIVE TEST"
    assert row["decision"] == "INCOMPLETE" and row["flags"] == ["CALLBACK"]
    assert other.get("/api/records").json()["live"] == 0
    url = "/api/records/" + sid + "/verify"
    assert other.post(url).status_code == 404
    assert owner.post(url).json()["valid"]


def test_review_access_is_checked_on_every_read_and_verification(monkeypatch):
    monkeypatch.setenv("JUDGE_TOKEN", "synthetic-access")
    records.seed()
    client = TestClient(app)
    url = "/api/records"
    headers = {"X-Samjho-Key": "synthetic-access"}
    assert client.get(url).status_code == 403
    assert client.get(url, headers={"X-Samjho-Key": "wrong"}).status_code == 403
    r = client.get(url, headers=headers)
    assert r.headers["cache-control"] == "no-store"
    target = url + "/" + r.json()["rows"][0]["session_id"] + "/verify"
    assert client.post(target).status_code == 403
    assert client.post(target, headers=headers).json()["valid"]
    assert client.post(url + "/unknown/verify", headers=headers).status_code == 404


def test_queue_failure_does_not_break_the_call(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("queue unavailable")
    monkeypatch.setattr(records, "add", fail)
    s = Session()
    s.start()
    assert verify_record(s.abandon("disconnect")[-1]["record"])


def test_bad_seed_file_does_not_stop_startup(tmp_path):
    assert records.seed(tmp_path / "missing") == 0


def test_stored_copy_is_immutable_from_the_callers_point_of_view():
    s = Session()
    s.start()
    rec = s.abandon("test")[-1]["record"]
    rec["entries"].clear()
    assert records.verify(s.id)["valid"]


def test_queue_is_bounded_newest_first_and_masks_numbers():
    session = Session(synthetic=True)
    session.start()
    rec = session.abandon("test")[-1]["record"]
    for i in range(501):
        records.add({**rec, "session_id": str(i)}, channel="phone", borrower="+919999999999")
    data = records.overview(None, limit=2)
    assert data["total"] == 500
    assert [r["session_id"] for r in data["rows"]] == ["500", "499"]
    assert all(not r["borrower"] for r in data["rows"])
    assert records.verify("0") is None and records.overview("")["live"] == 0


def test_seed_is_repeatable_and_examples_do_not_create_live_sessions():
    assert records.seed() == 9
    assert records.seed() == 0
    client = TestClient(app)
    assert client.get("/api/example/clean_pass").status_code == 200
    data = client.get("/api/records?limit=1").json()
    assert data["total"] == 9 and data["live"] == 0 and len(data["rows"]) == 1
    assert client.get("/api/records?limit=501").status_code == 422


def test_consent_never_erases_an_open_question_or_unresolved_fact():
    rec = examples.run(examples.scenarios()["clean_pass"])[-1][-1]["record"]
    records.add({**rec, "questions_for_lender": ["private question"]})
    records.add({**rec, "understood_all": False})
    data = records.overview(None)
    assert all(r["status"] == "Needs a person" for r in data["rows"])
    assert "private question" not in json.dumps(data)


def test_refusal_is_respected_and_no_case_is_routed():
    records.seed()
    row, = (r for r in records.overview(None)["rows"] if r["decision"] == "NO")
    assert "Respect the refusal" in row["action"] and row["status"] != "Clear"


def test_lender_uses_local_assets_and_prints_only_the_summary():
    client = TestClient(app)
    page = client.get("/lender").text
    css = client.get("/static/lender.css").text
    js = client.get("/static/lender.js").text
    assert "Print summary" in page and "@media print" in css and "window.print()" in js
    assert "https://" not in page + js + css and "innerHTML" not in js
