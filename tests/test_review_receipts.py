"""Signed review status describes the end of a conversation, independent of later work."""
import base64
import json
import sys
from dataclasses import replace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app import challenge, examples, receipts, records
from app.flow import Session
from app.loan import SAMPLE_LOAN, SECOND_LOAN
from scripts import verify_receipt


def _session(*replies, loan=SAMPLE_LOAN):
    s = Session(loan, lang="en", synthetic=True)
    s.start()
    if not replies:
        return s.abandon("disconnect")[-1]
    for line in (*challenge._OPENING["en"], *replies):
        events = s.hear(line)
    assert s.done
    return events[-1]


@pytest.mark.parametrize("replies,decision,review", [
    (("I agree",), "given", False),
    (("Can I get a copy in my language?", "I agree"), "given", True),
    (("Someone asked for extra money.", "I agree"), "not_given", True),
    (("Someone asked for extra money.", "No."), "declined", True),
    (("No.",), "declined", True),
    (("I need more time",), "deferred", True),
    ((), "incomplete", True),
])
def test_signed_review_status_matches_queue_without_reasons(replies, decision, review):
    result = _session(*replies)
    receipt, record = result["receipt"], result["record"]
    records.add(record, label="SYNTHETIC")
    row, = records.overview(None)["rows"]
    doc = receipt["document"]
    assert doc["schema"] == 2 and doc["decision"] == decision
    assert doc["review_needed"] is review
    assert row["status"] == ("Needs a person" if review else "Clear")
    assert all(value not in json.dumps(receipt) for value in (
        "HOLD_REVIEW", "CALLBACK", "in my language", "extra money", "decline_reason", "questions_for_lender",
    ))
    assert receipts.verify(receipt, receipts.public_key(), record)
    doc["review_needed"] = not review
    assert not receipts.verify(receipt, receipts.public_key())


def _sign(doc, version):
    # Build the wire format separately from the implementation, including old archives.
    key = Ed25519PrivateKey.generate()
    message = f"Samjho receipt v{version}\n" + json.dumps(doc, separators=(",", ":"), sort_keys=True)
    signed = {"document": doc, "signature": base64.b64encode(key.sign(message.encode())).decode()}
    return signed, base64.b64encode(key.public_key().public_bytes_raw()).decode()


def _legacy(event):
    doc = dict(event["receipt"]["document"], schema=1)
    doc.pop("review_needed", None)
    return _sign(doc, 1)


@pytest.mark.parametrize("name", list(examples.scenarios()))
def test_original_receipts_still_verify_with_and_without_record(name):
    event = examples.run(examples.scenarios()[name])[-1][-1]
    receipt, key = _legacy(event)
    assert receipts.verify(receipt, key)
    assert receipts.verify(receipt, key, event["record"])
    assert not receipts.verify(*_sign(dict(receipt["document"], review_needed=True), 1))
    assert not receipts.verify(*_sign(dict(receipt["document"], schema=2), 2))


@pytest.mark.parametrize("change", [
    {"review_needed": "false"}, {"review_needed": 0}, {"review_needed": None},
    {"schema": True}, {"schema": 2.0}, {"schema": 3}, {"mode": "demo"},
    {"decision": "unknown"}, {"language": 3}, {"language": "unknown"}, {"seal": "short"},
    {"after": 6}, {"before": False}, {"before": -1}, {"weekly": 10**8}, {"insurance": 0},
    {"cash": 1}, {"weeks": 99}, {"fee": 2.1}, {"private": "synthetic"},
])
def test_even_valid_signatures_require_exact_fields_types_and_math(change):
    doc = dict(_session("I agree")["receipt"]["document"], **change)
    assert not receipts.verify(*_sign(doc, 2))


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_issuer_rejects_different_terms_even_with_matching_loan_id(loan):
    event = _session(loan=loan)
    assert receipts.verify(event["receipt"], receipts.public_key(), event["record"])
    different = replace(loan, processing_fee=loan.processing_fee + 1)
    assert receipts.issue(event["record"], different, synthetic=True) is None


@pytest.mark.parametrize("change", [
    {"review_needed": True}, {"language": "hi"}, {"before": 4},
    {"decision": "declined", "review_needed": True}, {"after": 4, "review_needed": True},
    {"weekly": 1100, "total": 57200}, {"sanctioned": 50001, "cash": 48411},
])
def test_record_match_compares_the_entire_projection(change):
    event = _session("I agree")
    doc = dict(event["receipt"]["document"], **change)
    receipt, key = _sign(doc, 2)
    assert receipts.verify(receipt, key)
    assert not receipts.verify(receipt, key, event["record"])


@pytest.mark.parametrize("kind,expected", [
    ("old", "Review status unavailable"),
    ("clear", "Clear"),
    ("held", "Needs a person"),
    ("ambiguous", ""),
    ("changed", ""),
])
def test_cli_status_only_for_verified_receipts(tmp_path, monkeypatch, capsys, kind, expected):
    event = _session("I agree") if kind != "held" else _session("No.")
    receipt, key = _legacy(event) if kind == "old" else (event["receipt"], receipts.public_key())
    if kind == "changed":
        receipt["document"]["review_needed"] = True
    text = json.dumps(receipt)
    if kind == "ambiguous":
        text = text.replace('{"document":', '{"document": null, "document":')
    file, trust = tmp_path / "receipt.json", tmp_path / "key.txt"
    file.write_text(text, encoding="utf8")
    trust.write_text(key, encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["verify_receipt", str(file), "--key", str(trust)])
    assert verify_receipt.main() == int(not expected)
    output = capsys.readouterr()
    assert output.out.strip() == ("VALID" if expected else "UNVERIFIED")
    if expected:
        assert expected in output.err
    else:
        assert not output.err
