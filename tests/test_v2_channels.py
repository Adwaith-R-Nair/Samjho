"""End-to-end routing for the two demo statements. No calls leave the test client."""
import base64
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import loans, main, receipts, voice
from app.loan import SAMPLE_LOAN, SECOND_LOAN
from app.malayalam import MalayalamSession, example_steps
from app.sessions import make_session
from scripts import verify_receipt
from tests.phone_fakes import call


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_live_malayalam_correction_refusal_and_receipt(loan, monkeypatch):
    monkeypatch.delenv("JUDGE_TOKEN", raising=False)
    client = TestClient(main.app)
    opening = client.post("/api/text/start", json={"lang":"ml", "loan":loan.loan_id}).json()
    say = next(e for e in opening["events"] if e["type"] == "say")
    assert say["text"] == say["ml"] and say["en"]
    for line in example_steps(loan):
        result = client.post("/api/text/say", json={"session_id":opening["session_id"], "text":line}).json()
    assert result["done"]
    event = result["events"][-1]
    record, proof = event["record"], event["receipt"]
    assert record["language"] == "ml" and record["consent"] == "declined"
    assert record["loan_id"] == loan.loan_id
    assert record["right_first_answer"] == 4 and record["right_after_samjho"] == 5
    key = client.get("/api/receipt-key")
    assert key.headers["cache-control"] == "no-store" and set(key.json()) == {"key", "mode"}
    assert receipts.verify(proof, key.json()["key"], record)
    assert proof["document"]["cash"] == loan.cash_in_hand
    assert proof["document"]["mode"] == "live test"
    assert client.post(f"/api/records/{record['session_id']}/verify").status_code == 200


def test_walkthrough_does_not_silently_switch_languages():
    client = TestClient(main.app)
    data = client.get("/api/example/malayalam?lang=ml").json()
    assert data["label"] == "SYNTHETIC"
    final = data["turns"][-1][-1]
    assert final["receipt"]["document"]["mode"] == "synthetic"
    assert final["record"]["consent"] == "declined"
    assert client.get("/api/example/clean_pass?lang=ml").status_code == 422


def test_typed_statement_cannot_enter_malayalam_even_if_same_values(env, fake):
    client = TestClient(main.app)
    key = loans.put(replace(SAMPLE_LOAN, extra={"source":"typed"}))
    assert client.post("/api/text/start", json={"lang":"ml", "loan":key}).status_code == 422
    assert call(client, lang="ml", loan=key).status_code == 422
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/browser?lang=ml&loan=" + key):
        pytest.fail("Should never accept a typed loan over mic")
    assert not fake.twilio.made


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_phone_keeps_malayalam_and_loan(env, fake, loan):
    assert call(TestClient(main.app), lang="ml", loan=loan.loan_id).status_code == 200
    pending, = fake.desk._pending.values()
    assert pending.lang == "ml" and pending.loan is loan


@pytest.mark.parametrize("lang", ["hi", "en", "ml"])
def test_browser_uses_second_loan_and_correct_voice(monkeypatch, lang):
    client = TestClient(main.app)
    monkeypatch.setenv("SARVAM_API_KEY", "dummy")
    sessions = []

    def worker(socket, session, *args, **kwargs):
        sessions.append(session)
        return None, None

    async def run(_worker):
        return None

    monkeypatch.setattr(voice, "build_worker", worker)
    monkeypatch.setattr(voice, "run_worker", run)
    client.get("/api/status")
    with client.websocket_connect(f"/ws/browser?lang={lang}&loan={SECOND_LOAN.loan_id}"):
        pass
    session, = sessions
    assert session.lang == lang and session.loan is SECOND_LOAN and session.meta["viewer"]
    assert isinstance(session, MalayalamSession) == (lang == "ml")
    assert voice.LANGS[lang].value.startswith(lang)
    assert voice._AMOUNT.search("ആയിരം രൂപ")


def test_signing_configuration_and_outage(monkeypatch):
    monkeypatch.setenv("SAMJHO_SIGNING_KEY", base64.b64encode(bytes(range(32))).decode())
    first, mode = receipts._load_key()
    second, _ = receipts._load_key()
    assert mode == "configured" and first.sign(b"test") == second.sign(b"test")
    monkeypatch.setenv("SAMJHO_SIGNING_KEY", "bad value")
    assert receipts._load_key() == (None, "unavailable")
    monkeypatch.setattr(receipts, "_key", None)
    assert not receipts.public_key()
    session = make_session(synthetic=True)
    session.start()
    assert session.abandon("test")[-1]["receipt"] is None


@pytest.mark.parametrize("mutation", ["none", "decision", "record", "json", "file"])
def test_offline_verification(tmp_path, mutation, monkeypatch, capsys):
    event = main.example("malayalam", "ml")["turns"][-1][-1]
    proof, key, record = [tmp_path / name for name in ("proof.json", "key.txt", "record.json")]
    if mutation == "decision":
        event["receipt"]["document"]["decision"] = "given"
    if mutation == "record":
        event["record"]["right_after_samjho"] = 0
    proof.write_text(json.dumps(event["receipt"]) if mutation != "json" else "{", encoding="utf8")
    record.write_text(json.dumps(event["record"]), encoding="utf8")
    if mutation != "file":
        key.write_text(receipts.public_key(), encoding="ascii")
    monkeypatch.setattr("sys.argv", ["verify_receipt",str(proof),"--key",str(key),"--record",str(record)])
    assert verify_receipt.main() == int(mutation != "none")
    assert capsys.readouterr().out.strip() == ("VALID" if mutation == "none" else "UNVERIFIED")
