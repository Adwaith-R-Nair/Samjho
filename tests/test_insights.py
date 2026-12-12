"""Only scoped, synthetic fixtures. No customer data or provider calls."""

import json

from fastapi.testclient import TestClient

from app import examples, insights, records
from app.flow import Session
from app.loan import FACTS
from app.main import app


def _sample(*lines):
    session = Session(synthetic=True, lang="en")
    session.start()
    for line in lines:
        session.hear(line)
    if not session.done:
        session.abandon("synthetic example")
    return session.record()


def test_empty_queue_has_no_recommendation_or_implied_success():
    data = insights.overview("")
    assert set(data) == {"live", "synthetic"}
    for group in data.values():
        assert group["focus"] is None and group["sessions"] == 0
        assert tuple(group["facts"]) == FACTS
        assert all(all(value == 0 for value in counts.values()) for counts in group["facts"].values())


def test_seeded_results_measure_the_first_miss_even_on_a_decline_or_drop():
    records.seed()
    group = insights.overview("")["synthetic"]
    assert group["sessions"] == 9 and group["focus"] == "cash_in_hand"
    assert group["facts"]["cash_in_hand"] == {
        "asked": 9, "first_right": 6, "missed": 3, "repaired": 3,
        "prompted": 0, "unresolved": 0, "never_asked": 0,
    }
    assert group["facts"]["frequency"]["repaired"] == 1
    assert group["facts"]["total"]["first_right"] == 9


def test_partial_calls_only_count_the_facts_with_a_recorded_check():
    records.add(_sample())
    records.add(_sample("yes", "next", "I get 48410 in hand"))
    records.add(_sample("yes", "next", "I get 50000 in hand", "50000", "50000"))
    group = insights.overview(None)["live"]
    assert group["facts"]["cash_in_hand"] == {
        "asked": 2, "first_right": 1, "missed": 1, "repaired": 0,
        "prompted": 0, "unresolved": 1, "never_asked": 1,
    }
    assert group["facts"]["deductions"]["never_asked"] == 3
    assert group["facts"]["deductions"]["missed"] == 0


def test_second_fact_can_improve_before_its_own_explanation():
    record = _sample("yes", "next", "50000 in hand, 1550 deducted", "48410 in hand, 1590 deducted")
    records.add(record)
    group = insights.overview(None)["live"]
    cash = group["facts"]["cash_in_hand"]
    deductions = group["facts"]["deductions"]
    assert cash["repaired"] == 1
    assert deductions["prompted"] == 1 and deductions["repaired"] == 0
    assert deductions["missed"] == 1


def test_rank_prioritises_number_of_first_misses_then_unresolved_and_never_conversion():
    repair = examples.run(examples.scenarios()["repair_then_pass"])[-1][-1]["record"]
    records.add(repair)
    records.add(_sample("yes", "next", "48410 in hand, 1500 deducted"))
    assert insights.overview(None)["live"]["focus"] == "deductions"
    records.add(repair)
    assert insights.overview(None)["live"]["focus"] == "cash_in_hand"
    before = insights.overview(None)
    records.clear()
    records.add({**repair, "consent": "declined"})
    records.add(_sample("yes", "next", "48410 in hand, 1500 deducted"))
    records.add({**repair, "consent": "deferred"})
    assert insights.overview(None) == before


def test_all_visible_records_and_partitions_balance_beyond_one_page():
    records.seed()
    record = _sample("yes", "next", "48410 in hand, 1500 deducted")
    for _ in range(105):
        records.add(record, viewer="sample")
    data = insights.overview("sample")
    assert data["live"]["sessions"] == 105 and data["synthetic"]["sessions"] == 9
    for group in data.values():
        for counts in group["facts"].values():
            assert counts["asked"] + counts["never_asked"] == group["sessions"]
            assert counts["first_right"] + counts["missed"] == counts["asked"]
            assert counts["repaired"] + counts["prompted"] + counts["unresolved"] == counts["missed"]


def test_insights_only_include_this_browser_and_never_expose_session_data():
    owner, other = TestClient(app), TestClient(app)
    records.seed()
    sid = owner.post("/api/text/start", json={}).json()["session_id"]
    owner.post("/api/text/say", json={"session_id": sid, "text": "synthetic-private-marker"})
    owner.post("/api/text/end", json={"session_id": sid})
    response = owner.get("/api/insights")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json()["live"]["sessions"] == 1
    data = other.get("/api/insights").json()
    assert data["live"]["sessions"] == 0 and data["synthetic"] == response.json()["synthetic"]
    for key in (sid, "synthetic-private-marker", "session_id", "consent", "entries", "borrower",
                "viewer", "questions", "words", "scenario", "seal", "channel", "contact", "decision"):
        assert key not in response.text


def test_insights_enforce_reviewer_scope_and_never_export_metadata(monkeypatch):
    monkeypatch.setenv("JUDGE_TOKEN", "synthetic-token")
    record = _sample("yes", "next", "48410 in hand")
    records.add(record, viewer="private-viewer", borrower="+91XXXXXX0001", scenario="private-scenario")
    client = TestClient(app)
    url = "/api/insights"
    assert client.get(url).status_code == 403
    assert client.get(url, headers={"X-Samjho-Key": "wrong"}).status_code == 403
    data = client.get(url, headers={"X-Samjho-Key": "synthetic-token"}).json()
    assert data["live"]["sessions"] == 1 and data["live"]["focus"] is None
    assert "XXXX" not in json.dumps(data) and "private" not in json.dumps(data)


def test_summary_assets_are_local_and_excluded_from_print():
    client = TestClient(app)
    page = client.get("/lender").text
    assert 'id="insights"' in page and "insights.js" in page and "insights.css" in page
    js = client.get("/static/insights.js").text
    css = client.get("/static/insights.css").text
    assert "@media print" in css and "innerHTML" not in js
    assert "https://" not in css + js
