"""Exercise the public browser path behind a TLS terminator, without network access."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

HOST = "voice.example"
ORIGIN = f"https://{HOST}"


@pytest.fixture
def edge(monkeypatch):
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", HOST)
    # This represents only the last hop between the proxy and the worker.
    return TestClient(app, base_url=f"http://{HOST}", headers={"Origin": ORIGIN})


def test_public_story_and_typed_start_use_external_origin(edge):
    answer = edge.post("/api/guide", json={
        "lang": "en", "loan": "SAMPLE-JLG-50000", "question": "cash in hand",
    })
    assert answer.status_code == 200
    assert answer.json()["audio"]
    assert edge.post("/api/text/start", json={"lang": "en"}).status_code == 200


def test_public_viewer_cookie_is_secure_even_on_internal_http(edge):
    cookie = edge.get("/api/status").headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("secure", "httponly", "samesite=strict"))


def test_watch_uses_the_same_public_scheme_as_posts(edge):
    with edge.websocket_connect("ws://voice.example/ws/watch?id=missing") as ws:
        assert ws.receive_json()["case"] == "WATCH_UNKNOWN"


@pytest.mark.parametrize("origin", ["http://voice.example", "https://other.example", "https://voice.example:8443"])
def test_public_host_accepts_only_its_own_secure_browser_origin(edge, origin):
    assert edge.post("/api/text/start", json={}, headers={"Origin": origin}).status_code == 403


def test_forwarded_headers_alone_do_not_change_a_local_origin(edge):
    client = TestClient(app, base_url="http://localhost:7860")
    forwarded = {"X-Forwarded-Host": HOST, "X-Forwarded-Proto": "https"}
    for origin in (ORIGIN, "https://localhost:7860"):
        assert client.post("/api/text/start", json={}, headers={**forwarded, "Origin": origin}).status_code == 403
    local = client.post("/api/text/start", json={}, headers={"Origin": "http://localhost:7860"})
    assert local.status_code == 200
    assert "secure" not in local.headers["set-cookie"].lower()


def test_health_identifies_the_deployed_commit_only_for_a_valid_sha(monkeypatch):
    client = TestClient(app)
    name = "X-Samjho-Revision"
    for value in ("", "unknown", "a" * 39, "z" * 40):
        monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", value)
        assert name not in client.get("/healthz").headers
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "a1b2c3d4" * 5)
    result = client.get("/healthz")
    assert result.json() == {"ok": True}
    assert result.headers[name] == "a1b2c3d4a1b2"
