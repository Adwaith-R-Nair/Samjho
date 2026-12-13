"""Exercise the SIP lab through the public HTTP and browser voice boundaries."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import answer, main, voice
from app.invest import SipPractice
from app.loan import SAMPLE_LOAN

HOST = "voice.example"
ORIGIN = f"https://{HOST}"
MIC = f"wss://{HOST}/ws/browser?invest=1"


@pytest.fixture
def client(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Practice must never enter loan, advice, call or recording services")

    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", HOST)
    monkeypatch.setattr(main.records, "add", forbidden)
    monkeypatch.setattr(main.receipts, "issue", forbidden)
    monkeypatch.setattr(main.phone, "desk", forbidden)
    monkeypatch.setattr(answer, "gemini_answer", forbidden)
    monkeypatch.setattr(voice, "make_session", forbidden)
    monkeypatch.setattr(voice, "Recorder", forbidden)
    return TestClient(main.app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def turn(client, question="", plan=None, lang="en"):
    body = {**(plan or {}), "lang": lang, "question": question}
    result = client.post("/api/invest", json=body)
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    state, speech = result.json()["events"]
    assert state["type"] == "invest" and speech["type"] == "say"
    assert speech["text"] and speech["en"]
    assert (speech["text"] == speech["en"]) == (lang == "en")
    return state


def test_keyless_page_and_typed_session(client):
    page = client.get("/invest")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    assert "/static/invest.js" in page.text
    assert client.post("/api/invest", json={}).json()["events"][0] == turn(client)
    with client.websocket_connect(MIC + "&lang=en") as socket:
        assert socket.receive_json()["case"] == "KEY_NOT_SET"
    start = turn(client, "Compare")
    assert start["plan"] == {"amount": 1000, "budget": 6000, "shock": False, "quiz": None}
    assert start["model"]["contributed"] == 12000
    assert {p["id"]: p["value"] for p in start["model"]["paths"]} == {"dip": 14223, "rally": 10546}
    budget = turn(client, "Check budget", start["plan"])["model"]
    assert (budget["weekly"], budget["four"], budget["five"]) == (1095, 620, -475)


@pytest.mark.parametrize("amount,budget", [(100, 0), (10000, 50000)])
def test_inclusive_practice_limits(client, amount, budget):
    state = turn(client, "Check budget", {"amount": amount, "budget": budget})
    assert state["model"]["contributed"] == amount * 12
    assert state["model"]["five"] == budget - 5 * SAMPLE_LOAN.instalment - amount


def test_carry_only_explicit_practice_state_between_turns(client):
    changed = turn(client, "Invest 2000 a month", {"budget": 7000})
    assert changed["plan"]["amount"] == 2000 and changed["model"]["contributed"] == 24000
    crash = turn(client, "Market crash", changed["plan"])
    assert crash["plan"]["shock"] and all(p["end_nav"] == 80 for p in crash["model"]["paths"])
    restored = turn(client, "Reset market", crash["plan"])
    assert restored["plan"] == changed["plan"] and restored["model"] == changed["model"]
    assert restored["plan"]["budget"] == 7000
    assert turn(client)["plan"] == {"amount": 1000, "budget": 6000, "shock": False, "quiz": None}


@pytest.mark.parametrize("lang,commands", [
    ("en", ["Quiz me", "yes", "no", "fewer", "more", "Stop"]),
    ("hi", ["सवाल पूछो", "हाँ", "नहीं", "कम", "ज़्यादा", "बंद करो"]),
])
def test_quiz_corrections_and_stop(client, lang, commands):
    plan = None
    for command, expected in zip(commands, ["risk", "risk", "units", "units", None, None], strict=True):
        state = turn(client, command, plan, lang)
        plan = state["plan"]
        assert plan["quiz"] == expected
        assert state["finished"] == (command == commands[-1])


@pytest.mark.parametrize("body", [
    {"amount": 99}, {"amount": 10001}, {"amount": "1000"}, {"amount": 1000.0},
    {"budget": -1}, {"budget": 50001}, {"budget": True}, {"shock": 1}, {"shock": "false"},
    {"lang": "fr"}, {"quiz": "complete"}, {"question": "x" * 301}, {"question": None},
    {"record": True}, {"loan": SAMPLE_LOAN.loan_id}, {"phone": "synthetic-only"},
])
def test_strict_and_private_validation(client, body):
    result = client.post("/api/invest", json=body)
    assert result.status_code == 422 and result.headers["cache-control"] == "no-store"
    assert "synthetic-only" not in result.text


def test_private_and_advice_requests_leave_plan_unchanged(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "dummy")
    plan = turn(client, "Quiz me")["plan"]
    for question, expected in (("my account number is 0000000000", "private"),
                               ("Which fund should I buy?", "boundary")):
        response = client.post("/api/invest", json={**plan, "question": question})
        assert "0000000000" not in response.text and question not in response.text
        state, speech = response.json()["events"]
        assert state["intent"] == expected and state["plan"] == plan
        assert speech["type"] == "say"


def test_reject_foreign_origin_and_large_requests(client):
    foreign = {"Origin": "https://other.example"}
    assert client.post("/api/invest", json={}, headers=foreign).status_code == 403
    assert client.post("/api/invest", json={"question": "a" * 16384}).status_code == 413
    with pytest.raises(WebSocketDisconnect) as refused, client.websocket_connect(MIC, headers=foreign):
        pytest.fail("Foreign origin accepted")
    assert refused.value.code == 1008


@pytest.mark.parametrize("query", [
    "invest=2", "invest=1&guide=1", "invest=1&lab=1", "invest=1&record=1",
    "invest=1&lang=ml&record=1", "invest=1&lang=de", f"invest=1&loan={SAMPLE_LOAN.loan_id}",
])
def test_reject_mixed_voice_modes(client, query):
    url = f"wss://{HOST}/ws/browser?{query}"
    with pytest.raises(WebSocketDisconnect) as refused, client.websocket_connect(url):
        pytest.fail("Unsupported voice options accepted")
    assert refused.value.code == 1008


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
def test_hosted_mic_requires_viewer_and_never_records(client, monkeypatch, lang):
    seen = []

    def build(socket, session, *args, **kwargs):
        assert kwargs["recorder"] is None and isinstance(session, SipPractice)
        assert session.lang == lang
        return session, None

    async def run(session):
        seen.append(session.start()[0])
        seen.append(session.hear("Compare")[0])
        seen.append(session.hear("Stop")[0])

    monkeypatch.setenv("SARVAM_API_KEY", "dummy")
    monkeypatch.setenv("RECORDING_ENABLED", "true")
    monkeypatch.setattr(voice, "build_worker", build)
    monkeypatch.setattr(voice, "run_worker", run)
    url = f"{MIC}&lang={lang}"
    with client.websocket_connect(url) as socket, pytest.raises(WebSocketDisconnect) as refused:
        socket.receive_json()
    assert refused.value.code == 1008 and not seen
    client.get("/api/status")
    with client.websocket_connect(url):
        pass
    assert seen == [turn(client, command, lang=lang) for command in ("", "Compare", "Stop")]
