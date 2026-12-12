"""Transcript-free evidence is independently verifiable with the issuer's public key."""
import base64
import copy
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from app import examples, receipts
from app.flow import Session
from app.loan import SAMPLE_LOAN, SECOND_LOAN
from app.record import Ledger, verify_record


def finish(name="informed_no"):
    return examples.run(examples.scenarios()[name])[-1][-1]


def _isolated_python(source, *args):
    # Never pass along developer credentials to the fresh process. Windows needs SystemRoot.
    env = {name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR") if name in os.environ}
    env["PYTHON_DOTENV_DISABLED"] = "1"
    subprocess.run([sys.executable, "-c", textwrap.dedent(source), *args], env=env,
                   cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, timeout=30)


@pytest.mark.parametrize("mode", ["configured", "unavailable", "temporary"])
def test_server_startup_uses_settings_before_selecting_a_key(mode):
    _isolated_python("""
        import base64, io, os, sys
        import dotenv
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        expected = sys.argv[1]
        key = Ed25519PrivateKey.generate()
        encoded = base64.b64encode(key.private_bytes_raw()).decode()
        setting = {"configured": encoded, "unavailable": "bad value", "temporary": ""}[expected]
        load = dotenv.load_dotenv
        dotenv.load_dotenv = lambda: load(stream=io.StringIO("SAMJHO_SIGNING_KEY=" + setting))
        os.environ.pop("PYTHON_DOTENV_DISABLED")

        from app import main, receipts
        status = main.receipt_key()
        assert status["mode"] == expected
        if expected == "configured":
            assert base64.b64decode(status["key"]) == key.public_key().public_bytes_raw()
        assert bool(status["key"]) == (expected != "unavailable")
        event = main.example("clean_pass")["turns"][-1][-1]
        assert (event["receipt"] is None) == (expected == "unavailable")
        os.environ.pop("SAMJHO_SIGNING_KEY", None)
        receipts.configure_issuer()
        assert main.receipt_key() == status
    """, mode)


def test_offline_checker_never_initializes_the_issuer():
    _isolated_python("""
        import os, sys
        getenv = os.getenv
        def private_settings_forbidden(name, *args):
            assert name != "SAMJHO_SIGNING_KEY"
            return getenv(name, *args)
        os.getenv = private_settings_forbidden
        from scripts.verify_receipt import verify
        assert verify({"document": {"schema": 1}, "signature": ""}, "") is False
        assert "app.config" not in sys.modules
    """)


@pytest.mark.parametrize("scenario", list(examples.scenarios()))
def test_signed_projection_matches_sealed_record_without_private_words(scenario):
    event = finish(scenario)
    receipt, record = event["receipt"], event["record"]
    payload = receipt["document"]
    assert receipts.verify(receipt, receipts.public_key(), record)
    assert receipts.verify(json.loads(json.dumps(receipt)), receipts.public_key())
    assert payload["decision"] == record["consent"]
    assert payload["before"] == record["right_first_answer"]
    assert payload["after"] == record["right_after_samjho"]
    assert payload["mode"] == "synthetic"
    assert payload["seal"] == record["seal_sha256"]
    assert set(payload) == {"schema", "mode", "seal", "decision", "before", "after", "review_needed",
                            "sanctioned", "fee", "insurance", "cash", "weeks", "weekly", "total", "language"}
    assert not any(word in json.dumps(receipt) for word in ("transcript", "HOLD_REVIEW", "CALLBACK",
                                                              "session_id", "her_words", "borrower", "officer"))


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_abandoned_live_test_keeps_loan_math_without_transcript(loan):
    session = Session(loan)
    session.start()
    session.hear("synthetic private sentence")
    result = session.abandon("test")[-1]
    doc = result["receipt"]["document"]
    assert doc["mode"] == "live test" and doc["decision"] == "incomplete"
    assert doc["cash"] == loan.cash_in_hand == doc["sanctioned"] - doc["fee"] - doc["insurance"]
    assert doc["weekly"] * doc["weeks"] == doc["total"] == loan.total_repayable
    assert "synthetic private sentence" not in json.dumps(result["receipt"])


@pytest.mark.parametrize("edit", [
    {"after": 0}, {"decision": "given"}, {"mode": "live test"}, {"fee": 0},
    {"seal": "0" * 64}, {"extra": "text"}, {"schema": 1}, {"cash": True}, {"review_needed": False},
])
def test_modified_projection_is_rejected(edit):
    receipt = finish()["receipt"]
    receipt["document"].update(edit)
    assert not receipts.verify(receipt, receipts.public_key())


@pytest.mark.parametrize("junk", [None, [], {}, "abc", {"document":{}}, {"signature":"!", "document":{"schema":1}}])
def test_verifier_rejects_malformed_receipts(junk):
    assert not receipts.verify(junk, receipts.public_key())


def test_rewritten_record_with_fresh_chain_cannot_match_the_receipt():
    event = finish()
    record = copy.deepcopy(event["record"])
    record["consent"] = "given"
    chain = Ledger()
    for entry in record["entries"]:
        if entry["kind"] == "summary":
            entry["consent"] = "given"
        chain.append(entry["kind"], **{k: v for k, v in entry.items() if k not in ("kind", "seq", "t")})
    record.update(entries=chain.entries, seal_sha256=chain.head)
    assert verify_record(record)
    assert not receipts.verify(event["receipt"], receipts.public_key(), record)


def test_wrong_key_and_edited_signature_are_rejected():
    signed = finish()["receipt"]
    wrong = base64.b64encode(bytes(32)).decode()
    assert not receipts.verify(signed, wrong)
    assert not receipts.verify(signed, "junk")
    assert not receipts.verify({**signed, "signature": "!"}, receipts.public_key())
    assert not receipts.verify({**signed, "public_key": wrong}, receipts.public_key())


def test_signer_outage_preserves_session_and_never_returns_unsigned_proof(monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("test key unavailable")
    monkeypatch.setattr(receipts, "issue", unavailable)
    event = finish()
    assert event.get("receipt") is None and verify_record(event["record"])
