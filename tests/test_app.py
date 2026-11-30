import pytest
from fastapi.testclient import TestClient

from app.main import app

KEYS = [
    "SARVAM_API_KEY",
    "GOOGLE_API_KEY",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
    "TWILIO_FROM_NUMBER",
    "PUBLIC_BASE_URL",
    "JUDGE_TOKEN",
    "CALLS_ENABLED",
]


@pytest.fixture
def no_keys(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


def test_health_and_main_screen_without_keys(no_keys):
    client = TestClient(app)
    assert client.get("/healthz").json() == {"ok": True}
    page = client.get("/")
    assert page.status_code == 200
    assert "Samjho" in page.text
    assert client.get("/static/app.js").status_code == 200


def test_status_names_missing_keys_and_keeps_text_and_replay_on(no_keys):
    status = TestClient(app).get("/api/status").json()
    assert status["voice"] == {"ready": False, "reason": "SARVAM_API_KEY not set"}
    assert status["phone"]["ready"] is False
    assert status["text"]["ready"] is True
    assert "ready" in status["replay"]  # on only once a consented real session is added under replays/


def test_status_never_echoes_a_key(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "sk_secret_value_123")
    body = TestClient(app).get("/api/status").text
    assert "sk_secret_value_123" not in body
    assert '"voice":{"ready":true' in body.replace(" ", "")


def test_a_huge_typed_number_is_noise_not_a_crash():
    # 309 digits overflowed to infinity and returned a 500 in typing mode (code review fuzzer, 30 Nov).
    c = TestClient(app)
    sid = c.post("/api/text/start", json={"lang": "en"}).json()["session_id"]
    c.post("/api/text/say", json={"session_id": sid, "text": "yes"})
    c.post("/api/text/say", json={"session_id": sid, "text": "next"})
    r = c.post("/api/text/say", json={"session_id": sid, "text": "9" * 400})
    assert r.status_code == 200


def test_a_voice_socket_from_another_site_is_refused():
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with TestClient(app).websocket_connect("/ws/browser", headers={"origin": "https://evil.example"}) as ws:
            ws.receive_json()


def test_the_phone_stream_is_refused_when_calls_are_off(monkeypatch):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    monkeypatch.setenv("CALLS_ENABLED", "false")
    with pytest.raises(WebSocketDisconnect):
        with TestClient(app).websocket_connect("/ws/twilio") as ws:
            ws.receive_json()


def test_too_many_typing_starts_from_one_address_are_refused(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "_starts", {})
    c = TestClient(app)
    codes = [c.post("/api/text/start", json={"lang": "hi"}).status_code for _ in range(main.STARTS_PER_MINUTE + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}
