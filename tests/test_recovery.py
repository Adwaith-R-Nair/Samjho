"""Opt-in, operator-only handoff lookup after losing the in-memory desk."""
import base64
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from app import challenge, records, recovery
from app.sessions import make_session

SEAL = "abcdef01" * 8
CASE = (SEAL, "NO", "protect", "typed")


def fresh_key():
    return base64.b64encode(os.urandom(32)).decode("ascii")


@pytest.fixture
def desk(monkeypatch, tmp_path):
    monkeypatch.setenv("SAMJHO_REVIEW_DIR", str(tmp_path))
    monkeypatch.setenv("SAMJHO_REVIEW_KEY", fresh_key())
    return tmp_path / "handoffs.sqlite3"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "scripts/recover_handoff.py", *args],
        check=False, text=True, capture_output=True, timeout=10,
    )


def test_off_without_opt_in(monkeypatch):
    monkeypatch.delenv("SAMJHO_REVIEW_KEY", raising=False)
    monkeypatch.delenv("SAMJHO_REVIEW_DIR", raising=False)
    assert recovery.save(*CASE) == "off"
    assert recovery.lookup(SEAL) is None


@pytest.mark.parametrize(("var", "value"), [
    ("SAMJHO_REVIEW_DIR", ""),
    ("SAMJHO_REVIEW_DIR", "."),
    ("SAMJHO_REVIEW_DIR", str(Path(recovery.__file__).resolve().parents[1])),
    ("SAMJHO_REVIEW_DIR", str(Path(recovery.__file__).resolve().parent)),
    ("SAMJHO_REVIEW_KEY", ""),
    ("SAMJHO_REVIEW_KEY", "bad base64!"),
    ("SAMJHO_REVIEW_KEY", base64.b64encode(b"x" * 16).decode()),
])
def test_broken_config_does_not_fall_back_to_plaintext(desk, monkeypatch, var, value):
    monkeypatch.setenv(var, value)
    assert recovery.save(*CASE) == "unavailable"
    assert recovery.lookup(SEAL) is None
    assert not desk.exists()


@pytest.mark.parametrize(("field", "bad"), [
    (0, SEAL[:16]), (0, "private" * 12), (1, "No. Private words."),
    (2, "redial"), (3, "+919999999999"), (3, None),
])
def test_reject_non_protocol_values(desk, field, bad):
    values = list(CASE)
    values[field] = bad
    assert recovery.save(*values) == "unavailable"
    assert not desk.exists()


@pytest.mark.parametrize(("decision", "step", "channel"), [
    ("NO", "close", "phone"), ("NO", "protect", "browser"), ("YES", "file", "typed"),
    ("YES", "clarify", "phone"), ("INCOMPLETE", "stop", "browser"), ("LATER", "wait", "typed"),
    ("NOT STARTED", "stop", "typed"), ("NOT SEALED", "clarify", "typed"), ("STOPPED", "stop", "typed"),
])
def test_fixed_schema_and_full_seal_only(desk, decision, step, channel):
    assert recovery.lookup(SEAL) is None
    assert not desk.exists()
    assert recovery.save(SEAL, decision, step, channel) == "saved"
    assert recovery.lookup(SEAL) == {"decision": decision, "step": step, "channel": channel}
    assert recovery.lookup(SEAL[:16]) is None
    assert recovery.lookup("0" * 64) is None
    assert SEAL.encode() not in desk.read_bytes()
    assert bytes.fromhex(SEAL) not in desk.read_bytes()


def test_same_seal_cannot_change_a_decision_or_fill_the_queue(desk):
    assert recovery.save(*CASE) == "saved"
    assert recovery.save(*CASE) == "saved"
    assert recovery.save(SEAL, "YES", "file", "typed") == "unavailable"
    assert recovery.lookup(SEAL)["decision"] == "NO"
    with closing(sqlite3.connect(desk)) as db:
        assert db.execute("SELECT count(*) FROM handoffs").fetchone()[0] == 1


def test_wrong_key_cannot_retrieve_or_append(desk, monkeypatch):
    assert recovery.save(*CASE) == "saved"
    with monkeypatch.context() as patch:
        patch.setenv("SAMJHO_REVIEW_KEY", fresh_key())
        assert recovery.lookup(SEAL) is None
        assert recovery.save("0" * 64, "YES", "file", "phone") == "unavailable"
        failed = run_cli(SEAL)
        assert failed.returncode == 1 and "UNAVAILABLE" in failed.stdout
        assert os.environ["SAMJHO_REVIEW_KEY"] not in failed.stdout + failed.stderr
    assert recovery.lookup(SEAL)["step"] == "protect"


@pytest.mark.parametrize("tamper", ["flip", "move", "delete", "broken_db"])
def test_corrupt_or_missing_data_never_suggests_file(desk, tamper):
    assert recovery.save(*CASE) == "saved"
    assert recovery.save("1" * 64, "YES", "file", "phone") == "saved"
    with closing(sqlite3.connect(desk)) as db, db:
        if tamper == "flip":
            blob = db.execute("SELECT payload FROM handoffs WHERE pos=1").fetchone()[0]
            db.execute("UPDATE handoffs SET payload=? WHERE pos=1", (blob[:-1] + bytes([blob[-1] ^ 1]),))
        elif tamper == "move":
            db.execute("UPDATE handoffs SET pos=3 WHERE pos=1")
        elif tamper == "delete":
            db.execute("DELETE FROM handoffs WHERE pos=1")
    if tamper == "broken_db":
        desk.write_bytes(b"unreadable")
    assert recovery.lookup(SEAL) is None
    if tamper != "delete":
        assert recovery.lookup("1" * 64) is None
        assert recovery.save(*CASE) == "unavailable"


def test_write_failure_and_locked_file_return_unavailable(desk):
    desk.mkdir()
    assert recovery.save(*CASE) == "unavailable"
    desk.rmdir()
    with closing(sqlite3.connect(desk)) as db:
        db.execute("BEGIN EXCLUSIVE")
        assert recovery.save(*CASE) == "unavailable"
        db.rollback()
    assert recovery.lookup(SEAL) is None


def test_most_recent_distinct_seals_only(desk, monkeypatch):
    # Exercise the real eviction boundary at a smaller capacity to avoid 501 disk syncs.
    assert recovery._LIMIT == 500
    monkeypatch.setattr(recovery, "_LIMIT", 3)
    for n in range(4):
        assert recovery.save(f"{n:064x}", "LATER", "wait", "phone") == "saved"
    assert recovery.lookup("0" * 64) is None
    assert recovery.lookup(f"{1:064x}")["decision"] == "LATER"
    assert recovery.lookup(f"{3:064x}")["step"] == "wait"
    with closing(sqlite3.connect(desk)) as db:
        assert db.execute("SELECT count(*),count(distinct length(payload)) FROM handoffs").fetchone() == (3, 1)


def test_local_query_does_not_print_key_seal_or_error_detail(desk):
    assert recovery.save(*CASE) == "saved"
    check = run_cli(SEAL)
    assert check.returncode == 0
    assert "NO" in check.stdout and "protect" in check.stdout
    assert "No contact" in check.stdout
    missing = run_cli("1" * 64)
    assert missing.returncode == 1 and "UNAVAILABLE" in missing.stdout
    malformed = run_cli(SEAL[:16])
    assert malformed.returncode == 1 and "UNAVAILABLE" in malformed.stdout
    for result in [check, missing, malformed]:
        assert not result.stderr
        assert SEAL not in result.stdout
        assert os.environ["SAMJHO_REVIEW_KEY"] not in result.stdout


def test_demo_restarts_after_commit_without_using_real_settings(desk):
    demo = subprocess.run([sys.executable, "scripts/recovery_drill.py"],
                          check=False, capture_output=True, text=True, timeout=30)
    assert demo.returncode == 0
    assert "NO | protect" in demo.stdout
    assert "synthetic" in demo.stdout.lower()
    assert not demo.stderr
    assert os.environ["SAMJHO_REVIEW_KEY"] not in demo.stdout
    assert not desk.exists()


def _live_row(*replies):
    session = make_session(lang="en", recording=False)
    session.meta.update(viewer="demo", channel="browser")
    session.start()
    for text in (*challenge._OPENING["en"], *replies):
        session.hear(text)
    assert session.done
    row, = records.overview("demo")["rows"]
    assert row["session_id"] == session.id
    return row


def _check(row):
    return records.rehearse(row["session_id"], "demo", row["seal"], row["handoff"]["step"])


def _unavailable(*args):
    raise OSError("simulated disk failure")


def test_write_exception_preserves_private_hold_and_refusal(desk, monkeypatch):
    monkeypatch.setattr(recovery, "save", _unavailable)
    row = _live_row("They asked for extra money", "No")
    assert not desk.exists()
    assert "Storage failed" in row["action"]
    assert (row["decision"], row["handoff"]["step"], row["recovery"]) == ("NO", "protect", "unavailable")
    assert records.verify(row["session_id"], "demo")["valid"]
    assert _check(row) == {"valid": False}


def test_failed_write_overrides_filing_advice(desk, monkeypatch):
    monkeypatch.setattr(recovery, "save", _unavailable)
    row = _live_row("I agree")
    assert row["decision"] == "YES" and "Storage failed" in row["action"]
    assert "File the check" not in row["action"]
    assert _check(row) == {"valid": False}


@pytest.mark.parametrize("fault", ["deleted", "changed", "lost_key", "io_error"])
def test_recheck_at_handoff_even_when_original_write_succeeded(desk, monkeypatch, fault):
    row = _live_row("I agree")
    assert row["recovery"] == "saved"
    assert row["handoff"]["step"] == "file"
    assert _check(row)["allowed"]
    if fault == "deleted":
        with closing(sqlite3.connect(desk)) as db, db:
            db.execute("DELETE FROM handoffs")
    elif fault == "changed":
        monkeypatch.setattr(recovery, "lookup", lambda _: {"decision": "NO", "step": "close", "channel": "browser"})
    elif fault == "lost_key":
        monkeypatch.delenv("SAMJHO_REVIEW_KEY")
    else:
        monkeypatch.setattr(recovery, "lookup", _unavailable)
    assert _check(row) == {"valid": False}
    assert records.verify(row["session_id"], "demo")["valid"]


def test_no_recovery_rows_for_seeded_examples_lab_or_unverified_records(desk):
    assert records.seed() > 0
    challenge.run("en", ["I agree"])
    record = make_session(lang="en", synthetic=True)
    record.start()
    ended = record.abandon("disconnect")[-1]["record"]
    records.add({**ended, "consent": "given"})
    assert not desk.exists()
