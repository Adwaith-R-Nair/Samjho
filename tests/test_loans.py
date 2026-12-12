"""Loan checks, cross-language grading and sealed session tests using synthetic figures."""

import copy
import dataclasses
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from app import examples
from tests.phone_fakes import call

# The coaching prompt offers refusal or time. It no longer gives an agreement script or recap.
GOLDEN = "7f7e2c7d15525ccc59ea45667fcb99983b531199192ba2d1d9270200dad01e2c"

SECOND_STEPS = ["हाँ", "आगे", "हाथ में तीस हज़ार आएँगे, एक हज़ार कटेगा, हर हफ्ते छह सौ पचासी भरना है, कुल चौंतीस हज़ार दो सौ पचास लौटाना है",
                "अच्छा, हाथ में उनतीस हज़ार आएँगे", "हाँ, अकेली हूँ", "नहीं, किसी ने नहीं माँगा", "हाँ, सहमत हूँ"]
GOOD_KFS = {
    "loan_id": "KFS-DEMO-1",
    "lender": "Typed lender (synthetic)",
    "sanctioned": 30000,
    "processing_fee": 600,
    "insurance": 400,
    "net_disbursed": 29000,
    "instalment": 685,
    "frequency": "weekly",
    "instalments": 50,
    "total_repayable": 34250,
    "apr_percent": 35.0,
}


def browser_round_trip(record):
    """What JSON.parse then JSON.stringify does: a whole-number float comes back as an integer."""
    def fix(x):
        if isinstance(x, float) and x.is_integer():
            return int(x)
        if isinstance(x, dict):
            return {k: fix(v) for k, v in x.items()}
        if isinstance(x, list):
            return [fix(v) for v in x]
        return x
    return fix(json.loads(json.dumps(record, ensure_ascii=False)))


def run(session, steps):
    ev = session.start()
    for step in steps:
        ev += session.hear(step)
    return ev, next((e["record"] for e in ev if e["type"] == "record"), None)


def test_sample_conversations_match_the_original_loan():
    digest = hashlib.sha256()
    for scenario in examples.scenarios().values():
        for language in ("hi", "en"):
            turns = examples.run(scenario, language)
            for turn in turns:
                for event in turn:
                    if event["type"] == "say":
                        for field in ("hi", "en", "text"):
                            digest.update((event[field] + "\n").encode())
            first = turns[-1][-1]["record"]["entries"][0]
            digest.update(json.dumps(sorted(set(first) - {"t"})).encode())
    assert digest.hexdigest() == GOLDEN


def test_both_seeded_loans_load_clean():
    from app.loan import LOANS, SAMPLE_LOAN, SECOND_LOAN, check
    assert check(SAMPLE_LOAN) == [] and check(SECOND_LOAN) == []
    assert check(SAMPLE_LOAN, net_disbursed=48_410) == [] and check(SECOND_LOAN, net_disbursed=29_000) == []
    assert list(LOANS) == ["SAMPLE-JLG-50000", "SAMPLE-JLG-30000"]


def test_the_close_pair_rule_is_five_percent_of_the_smaller_not_fifteen_of_the_larger():
    from app.loan import SAMPLE_LOAN, check
    cash, total = SAMPLE_LOAN.cash_in_hand, SAMPLE_LOAN.total_repayable
    assert (total - cash) / total < 0.15  # a 15% rule on the larger would refuse the shipped sample loan
    assert (total - cash) / cash > 0.05 and check(SAMPLE_LOAN) == []


def test_the_close_pair_limit_clears_the_green_bands():
    from app.loan import AMOUNT_FACTS, CLOSE_PAIR, TOLERANCE
    widest = max(TOLERANCE[f][0] for f in AMOUNT_FACTS)
    assert CLOSE_PAIR > (1 + widest) / (1 - widest) - 1  # if a tolerance is widened, this fails and the limit must move


def test_deductions_872_beside_instalment_890_is_refused_as_a_close_pair():
    from app.grade import grade
    from app.loan import Loan, check
    loan = Loan("CLOSE", "synthetic", 30_000, 500, 372, 890, "weekly", 50, 44_500, 30.0)
    assert grade("880", loan)["deductions"].status == "green"  # the false-pass path the rule exists for
    assert [r["code"] for r in check(loan)] == ["close_pair"]
    assert check(loan)[0]["kind"] == "limit" and "smaller" in check(loan)[0]["message"]


@pytest.mark.parametrize("loan_id", ["SAMPLE-JLG-50000", "SAMPLE-JLG-30000"])
def test_a_bare_number_never_passes_the_wrong_fact_on_a_seeded_loan(loan_id):
    from app.grade import grade
    from app.loan import AMOUNT_FACTS, LOANS, TOLERANCE, truth
    loan = LOANS[loan_id]
    def inside(v):
        return [f for f in AMOUNT_FACTS if abs(v - truth(loan, f)) / truth(loan, f) <= TOLERANCE[f][0]]
    seen = set()
    for f in AMOUNT_FACTS:
        t = truth(loan, f)
        for v in range(int(t * 0.95), int(t * 1.05) + 2):
            if v in seen:
                continue
            seen.add(v)
            greens = [k for k, x in grade(str(v), loan).items() if x.status == "green"]
            assert greens == inside(v), (v, greens, inside(v))


@pytest.mark.parametrize("loan_id", ["SAMPLE-JLG-50000", "SAMPLE-JLG-30000"])
def test_every_amount_of_a_seeded_loan_can_be_said_back_in_hindi_english_and_digits(loan_id):
    from app.grade import grade
    from app.loan import AMOUNT_FACTS, LOANS, truth
    from app.numwords import english_words, hindi_words
    loan = LOANS[loan_id]
    for fact in AMOUNT_FACTS:
        v = truth(loan, fact)
        for said in (hindi_words(v), english_words(v), str(v)):
            assert grade(said, loan, fact)[fact].status == "green", (fact, said)
    assert grade(f"haath mein {loan.sanctioned} aayenge", loan)["cash_in_hand"].status == "red"  # the classic miss


@pytest.mark.parametrize("change, net, code, kind", [
    ({}, 28_500, "not_add_up", "kfs"),
    ({"total_repayable": 36_000}, None, "total_mismatch", "kfs"),
    ({"total_repayable": 34_000}, None, "total_mismatch", "limit"),
    ({"apr_percent": 0.0}, None, "apr_missing", "kfs"),
    ({"frequency": "monthly"}, None, "not_weekly", "limit"),
    ({"instalments": 26, "total_repayable": 17_810}, None, "length", "limit"),
    ({"processing_fee": 6_000, "insurance": 400}, None, "deductions_share", "limit"),
    ({"processing_fee": 150, "insurance": 100}, None, "deductions_too_small", "limit"),
    ({"processing_fee": 500, "insurance": 500}, None, "same_amounts", "limit"),
    ({"insurance": 0}, None, "bad_field", "kfs"),
])
def test_each_refusal_fires_with_its_own_code(change, net, code, kind):
    from app.loan import SECOND_LOAN, check
    reasons = check(dataclasses.replace(SECOND_LOAN, **change), net)
    assert (code, kind) in [(r["code"], r["kind"]) for r in reasons], reasons


def test_an_amount_the_phone_mishears_in_hindi_is_refused():
    from app.loan import Loan, check
    loan = Loan("HARD", "synthetic", 40_000, 800, 480, 900, "weekly", 50, 45_000, 31.5)  # 38,720: "saat sau" or "saath sau"
    assert {r["code"] for r in check(loan)} == {"hard_to_hear"}


def test_the_unexplained_amount_is_named_in_rupees():
    from app.loan import SECOND_LOAN, check
    r = check(SECOND_LOAN, net_disbursed=28_500)
    assert len(r) == 1 and "Rs 500 is unexplained" in r[0]["message"]


def test_the_second_loan_reaches_a_seal_with_its_own_numbers():
    from app.flow import Session
    from app.loan import SECOND_LOAN, kfs_sha256
    from app.record import verify_record
    ev, rec = run(Session(SECOND_LOAN), SECOND_STEPS)
    assert rec["consent"] == "given" and rec["loan_id"] == "SAMPLE-JLG-30000"
    assert rec["right_first_answer"] == 4 and rec["right_after_samjho"] == 5 and rec["first_answer"]["cash_in_hand"] == "red"
    start = rec["entries"][0]
    assert start["kind"] == "session_start" and start["loan_source"] == "seeded"
    assert start["kfs_sha256"] == kfs_sha256(SECOND_LOAN) and start["loan"]["total_repayable"] == 34_250
    assert start["loan"]["apr_percent"] == "35.0"
    said = " ".join(e["hi"] + e["en"] for e in ev if e["type"] == "say")
    for sample_number in ("48,410", "1,590", "1,095", "56,940", "50,000", "अड़तालीस", "छप्पन"):
        assert sample_number not in said
    assert verify_record(rec) and verify_record(browser_round_trip(rec))


def test_the_sample_loan_session_start_entry_keeps_todays_shape():
    from app.flow import Session
    s = Session()
    s.start()
    assert sorted(s.ledger.entries[0]) == ["kind", "lang", "loan_id", "recording", "seq", "t"]


def test_changing_one_figure_of_the_loaded_loan_breaks_the_seal():
    from app.flow import Session
    from app.loan import SECOND_LOAN
    from app.record import verify_record
    _, rec = run(Session(SECOND_LOAN), SECOND_STEPS)
    forged = copy.deepcopy(rec)
    forged["entries"][0]["loan"]["total_repayable"] = 30_000
    assert verify_record(rec) and not verify_record(forged)


@pytest.fixture
def client():
    from app import loans, main

    main._sessions.clear()
    main._starts.clear()
    loans.clear()
    yield TestClient(main.app)
    loans.clear()
    main._sessions.clear()
    main._starts.clear()


def test_api_loans_lists_both_seeded_loans_with_their_true_values(client):
    rows = client.get("/api/loans").json()
    assert [r["id"] for r in rows] == ["SAMPLE-JLG-50000", "SAMPLE-JLG-30000"]
    assert rows[0]["cash_in_hand"] == 48_410 and rows[1] == {
        "id": "SAMPLE-JLG-30000", "lender": "Second sample microfinance lender (synthetic)", "source": "seeded",
        "sanctioned": 30_000, "cash_in_hand": 29_000, "deductions": 1_000, "instalment": 685, "frequency": "weekly",
        "instalments": 50, "total": 34_250}


def test_a_typed_session_on_the_second_loan_seals_that_loan(client):
    r = client.post("/api/text/start", json={"lang": "hi", "loan": "SAMPLE-JLG-30000"}).json()
    assert r["loan"]["id"] == "SAMPLE-JLG-30000" and "उनतीस हज़ार" not in r["events"][-1]["hi"]
    out = {}
    for step in SECOND_STEPS:
        out = client.post("/api/text/say", json={"session_id": r["session_id"], "text": step}).json()
    rec = next(e["record"] for e in out["events"] if e["type"] == "record")
    assert out["done"] and rec["loan_id"] == "SAMPLE-JLG-30000" and rec["consent"] == "given"


def test_no_loan_means_the_sample_loan_exactly_as_today(client):
    r = client.post("/api/text/start", json={"lang": "hi"}).json()
    assert r["loan"]["id"] == "SAMPLE-JLG-50000"
    from app import main
    assert sorted(main._sessions[r["session_id"]][1].ledger.entries[0]) == ["kind", "lang", "loan_id", "recording", "seq", "t"]


def test_an_unknown_loan_is_a_404_never_the_sample_loan(client):
    from app import main
    r = client.post("/api/text/start", json={"lang": "hi", "loan": "kfs_nope"})
    assert r.status_code == 404 and not main._sessions


def test_a_typed_kfs_that_adds_up_gives_a_loan_a_session_can_start_on(client):
    r = client.post("/api/kfs/check", json=GOOD_KFS).json()
    assert r["ok"] is True and r["loan"].startswith("kfs_") and r["facts"]["cash_in_hand"] == 29_000 and len(r["kfs_sha256"]) == 64
    s = client.post("/api/text/start", json={"lang": "en", "loan": r["loan"]}).json()
    assert s["loan"]["source"] == "typed" and s["loan"]["id"] == "KFS-DEMO-1"
    from app import main
    start = main._sessions[s["session_id"]][1].ledger.entries[0]
    assert start["loan_source"] == "typed" and start["kfs_sha256"] == r["kfs_sha256"]


def test_a_typed_kfs_with_one_wrong_figure_is_refused_and_nothing_is_stored(client):
    from app import loans
    r = client.post("/api/kfs/check", json=GOOD_KFS | {"net_disbursed": 28_500})
    body = r.json()
    assert r.status_code == 200 and body["ok"] is False and "loan" not in body
    assert body["headline"] == "The figures do not reconcile. The borrower's call has not started."
    assert body["reasons"][0]["code"] == "not_add_up" and not loans._typed


def test_a_loan_samjho_cannot_explain_yet_is_refused_in_different_words(client):
    body = client.post("/api/kfs/check", json=GOOD_KFS | {"frequency": "monthly"}).json()
    assert body["ok"] is False and body["headline"].startswith("Samjho cannot explain this loan safely yet")


@pytest.mark.parametrize("junk", [{}, {"sanctioned": "abc"}, {"sanctioned": -5, "instalments": True}, GOOD_KFS | {"apr_percent": "x"},
                                  GOOD_KFS | {"instalment": "six eighty five"}])
def test_junk_in_the_kfs_form_is_refused_never_a_500(client, junk):
    r = client.post("/api/kfs/check", json=junk)
    assert r.status_code == 200 and r.json()["ok"] is False


def test_numbers_typed_with_commas_are_read(client):
    assert client.post("/api/kfs/check", json=GOOD_KFS | {"sanctioned": "30,000", "net_disbursed": "29,000"}).json()["ok"] is True


def test_loading_a_kfs_needs_the_access_code_when_one_is_set(client, monkeypatch):
    monkeypatch.setenv("JUDGE_TOKEN", "demo-code")
    assert client.post("/api/kfs/check", json=GOOD_KFS).status_code == 403
    assert client.post("/api/kfs/check", json=GOOD_KFS | {"k": "demo-code"}).json()["ok"] is True


def test_only_fifty_typed_loans_are_kept():
    from app import loans
    from app.loan import SECOND_LOAN
    loans.clear()
    tokens = [loans.put(SECOND_LOAN) for _ in range(loans.MAX_TYPED + 3)]
    assert len(loans._typed) == loans.MAX_TYPED and loans.get(tokens[0]) is None and loans.get(tokens[-1]) is SECOND_LOAN


def test_a_phone_call_carries_the_chosen_loan(client, env, fake):
    from app.loan import SECOND_LOAN

    assert call(client, loan="nope").status_code == 404
    assert not fake.desk._pending
    assert call(client, loan=SECOND_LOAN.loan_id).status_code == 200
    assert [p.loan for p in fake.desk._pending.values()] == [SECOND_LOAN]


@pytest.mark.parametrize("field, value", [
    ("sanctioned", "30,,000"), ("net_disbursed", "2,9000"), ("insurance", True),
    ("instalment", "1" * 5000), ("apr_percent", "NaN"), ("apr_percent", "3.5e1"),
    ("loan_id", "SAMPLE-JLG-50000"), ("loan_id", "+919999999999"), ("lender", "<script>"),
])
def test_bad_or_ambiguous_input_is_never_accepted(client, field, value):
    data = client.post("/api/kfs/check", json=GOOD_KFS | {field: value}).json()
    assert not data["ok"] and "loan" not in data


def test_typed_fields_are_not_listed_as_public_loans(client):
    data = client.post("/api/kfs/check", json=GOOD_KFS).json()
    assert client.get("/api/loans").text.find(data["loan"]) == -1
    assert client.post("/api/text/start", json={"loan": GOOD_KFS["loan_id"]}).status_code == 404


def test_second_loan_stage_has_no_external_dependency(client):
    html = client.get("/stage").text
    js = client.get("/static/loans.js").text
    assert "Check a KFS" in html and "Example with one wrong figure" in html
    assert "innerHTML" not in js and "https://" not in js


def test_review_links_the_statement_hash_without_showing_user_supplied_names(client):
    fields = GOOD_KFS | {"lender": "नमूना संस्था"}
    receipt = client.post("/api/kfs/check", json=fields).json()
    sid = client.post("/api/text/start", json={"loan": receipt["loan"]}).json()["session_id"]
    client.post("/api/text/end", json={"session_id": sid})
    row, = client.get("/api/records").json()["rows"]
    assert row["proposal"] == "Typed KFS · " + receipt["kfs_sha256"][:12]
    assert fields["loan_id"] not in str(row) and fields["lender"] not in str(row)


def test_malformed_and_oversized_statements_create_no_loans(client):
    from app import loans

    for raw in (b"", b"not json", b"[1]", b"false"):
        assert client.post("/api/kfs/check", content=raw).json()["ok"] is False
    assert client.post("/api/kfs/check", content=b" " * 16_385).status_code == 413
    assert not loans._typed


def test_repayment_below_payout_requires_a_person():
    from app.loan import SECOND_LOAN, check

    low = dataclasses.replace(SECOND_LOAN, instalment=505, total_repayable=25_250)
    assert "repayment_range" in {r["code"] for r in check(low)}
