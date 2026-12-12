"""Synthetic browser, replay and phone fixtures. No network or real recordings."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import lines, main, phone, recording
from app.flow import Session
from app.record import verify_record
from tests.phone_fakes import SID, call


@pytest.fixture(autouse=True)
def clean_registry(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "_sessions", {})
    monkeypatch.setattr(main, "_starts", {})
    monkeypatch.setenv("SAMJHO_REPLAY_DIR", str(tmp_path / "demo"))
    monkeypatch.setattr(recording, "DEFAULT_DIR", tmp_path / "private")


def start(client):
    return client.post("/api/text/start", json={}).json()["session_id"]


@pytest.fixture
def privacy_check():
    session = Session(synthetic=True)
    session.start()
    for text in ("yes", "next", "48410 in hand, 1590 deducted, 1095 every week, total 56940"):
        session.hear(text)
    assert session.state == "alone"
    return session


@pytest.mark.parametrize("reply", [
    "No, I'm not by myself.", "No, I'm not really alone.", "I am not sure I am alone.",
    "I'm never alone.", "Maybe I'm alone", "Yes but my sister can hear me.",
    "No one except the officer is here", "I will be alone later", "Yes, I think so.",
    "नहीं, मैं अकेली तो नहीं हूँ।", "मैं अभी अकेला नहीं हूँ", "शायद मैं अकेली हूँ",
    "हाँ, लेकिन कोई सुन सकता है", "कोई नहीं है पर फोन स्पीकर पर है", "पता नहीं",
    "nahi main akeli toh nahi hoon", "main akela nhi hun", "shayad main akeli hoon",
    "haan, lekin didi sun rahi hai", "abhi nahi, baad mein akeli houngi",
])
def test_uncertain_privacy_skips_the_question_and_requests_a_callback(privacy_check, reply):
    events = privacy_check.hear(reply)
    assert privacy_check.state == "final_consent" and privacy_check.private_asked is False
    assert privacy_check.extra_money_reported is None and privacy_check.consent is None
    assert any(event.get("case") == "CALLBACK" for event in events)
    assert not any(event.get("en") == lines.private_check()["en"] for event in events)
    assert not any(event.get("state") == "private" for event in events)


@pytest.mark.parametrize("reply", [
    "Yes", "I'm by myself", "Yes, I am alone right now.", "No one else is here.", "Nobody is with me",
    "हाँ जी", "हाँ, मैं अकेली हूँ।", "मैं अकेला हूँ", "कोई नहीं है", "मेरे पास कोई और नहीं है",
    "haan ji", "haan main akeli hoon", "ji mai akela hun", "koi nahi hai", "mere saath koi aur nahi hai",
])
def test_clear_privacy_confirmation_still_opens_the_question(privacy_check, reply):
    events = privacy_check.hear(reply)
    assert privacy_check.state == "private" and privacy_check.private_asked is True
    assert any(event.get("en") == lines.private_check()["en"] for event in events)
    assert not any(event.get("case") == "CALLBACK" for event in events)


def test_only_original_viewer_can_reply_or_end_even_with_a_valid_id():
    owner, stranger = TestClient(main.app), TestClient(main.app)
    sid = start(owner)
    before, session = main._sessions[sid]
    for path in ("/api/text/say", "/api/text/end"):
        payload = {"session_id": sid, "text": "synthetic"}
        assert stranger.post(path, json=payload).status_code == 404
        stranger.get("/api/status")
        assert stranger.post(path, json=payload).status_code == 404
    assert not session.done and before == main._sessions[sid][0]
    assert not any(e["kind"] == "heard" for e in session.ledger.entries)
    assert owner.post("/api/text/say", json={"session_id": sid, "text": "haan"}).status_code == 200
    r = owner.post("/api/text/end", json={"session_id": sid})
    assert r.json()["done"] and verify_record(r.json()["events"][-1]["record"])
    assert owner.cookies["samjho_viewer"] not in r.text


def test_unsigned_or_modified_cookie_never_opens_a_viewer_scope():
    owner = TestClient(main.app, base_url="https://demo.example")
    r = owner.post("/api/text/start", json={})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    sid = r.json()["session_id"]
    owner.post("/api/text/end", json={"session_id": sid})
    viewer = main._sessions[sid][1].meta["viewer"]
    bad = viewer + "." + "0" * 64
    other = TestClient(main.app, headers={"Cookie": f"samjho_viewer={bad}"})
    assert other.get("/api/records").json()["live"] == 0
    assert other.post("/api/text/end", json={"session_id": sid}).status_code == 404
    assert other.get("/api/status").cookies["samjho_viewer"] != bad


@pytest.mark.parametrize("route", ["say", "end"])
def test_idle_cutoff_applies_without_another_start(route):
    client = TestClient(main.app)
    sid = start(client)
    _, session = main._sessions[sid]
    main._sessions[sid] = (time.monotonic() - main.SESSION_TTL, session)
    response = client.post("/api/text/" + route, json={"session_id": sid, "text": "yes"})
    assert response.status_code == 404 and sid not in main._sessions
    assert session.state == "consent"


def test_simultaneous_starts_cannot_overbook_the_registry(monkeypatch):
    monkeypatch.setattr(main, "MAX_SESSIONS", 3)
    with TestClient(main.app) as client, ThreadPoolExecutor(8) as pool:
        client.get("/api/status")
        results = list(pool.map(lambda _: client.post("/api/text/start", json={}).status_code, range(12)))
    assert results.count(200) == len(main._sessions) == 3 and results.count(429) == 9


def test_repeated_ends_make_one_record():
    with TestClient(main.app) as client, ThreadPoolExecutor(4) as pool:
        sid = start(client)
        ends = list(pool.map(lambda _: client.post("/api/text/end", json={"session_id": sid}).json(), range(4)))
        assert all(r["done"] for r in ends)
        record, = [e["record"] for r in ends for e in r["events"] if e["type"] == "record"]
        assert verify_record(record) and client.get("/api/records").json()["live"] == 1


def test_never_truncate_a_long_answer_or_echo_it_in_an_error():
    client = TestClient(main.app)
    sid = start(client)
    payload = {"session_id": sid, "text": "yes " + "x" * 496 + " no"}
    r = client.post("/api/text/say", json=payload)
    assert r.status_code == 422 and "500" in r.json()["detail"] and "xxxx" not in r.text
    assert r.headers["cache-control"] == "no-store" and main._sessions[sid][1].state == "consent"
    r = client.post("/api/text/say", json={"session_id": sid, "text": "x" * 500})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/api/text/start", "/api/text/say", "/api/call", "/api/call/end"])
def test_large_streamed_json_refused_before_parsing(path):
    chunks = iter([b" " * 8192, b" " * 8192, b"{}"])
    r = TestClient(main.app).post(path, content=chunks, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and r.headers["cache-control"] == "no-store"


def test_cross_site_writes_and_browser_sockets_refused():
    client = TestClient(main.app)
    headers = {"Origin": "https://unrelated.example"}
    assert client.post("/api/text/start", json={}, headers=headers).status_code == 403
    assert client.post("/api/text/start", json={}, headers={"Origin": "http://testserver"}).status_code == 200
    for path in ("/ws/browser", "/ws/watch"):
        with pytest.raises(WebSocketDisconnect), client.websocket_connect(path, headers=headers):
            pytest.fail("Unexpected connection")


def test_browser_voice_requires_a_viewer_when_remote(monkeypatch):
    from app import voice

    seen = []

    async def local_stub(websocket, lang, key, *, record, viewer, loan, guide, lab):
        seen.append(viewer)
        await websocket.close()

    monkeypatch.setenv("SARVAM_API_KEY", "dummy")
    monkeypatch.setattr(voice, "run_browser_session", local_stub)
    client = TestClient(main.app)
    for authorised in (False, True):
        if authorised:
            client.get("/api/status")
        with client.websocket_connect("/ws/browser", headers={"Origin": "http://testserver"}) as ws:
            with pytest.raises(WebSocketDisconnect) as closed:
                ws.receive_text()
            assert closed.value.code == (1000 if authorised else 1008)
    assert len(seen) == 1 and seen[0]


def test_watch_and_hang_up_require_the_original_browser(env, fake):
    owner, other = TestClient(main.app), TestClient(main.app)
    wid = call(owner).json()["watch_id"]
    other.get("/api/status")
    with other.websocket_connect("/ws/watch?id=" + wid) as ws:
        assert ws.receive_json()["case"] == "WATCH_UNKNOWN"
    assert other.post("/api/call/end", json={"watch_id": wid}).status_code == 404
    assert not fake.twilio.ended
    fake.desk.hub.close(wid)
    with owner.websocket_connect("/ws/watch?id=" + wid) as ws:
        assert ws.receive_json()["status"] == "ringing"
    assert owner.post("/api/call/end", json={"watch_id": wid}).status_code == 200
    assert not fake.desk._pending and not fake.desk._sids and not fake.desk.limiter.active()


def test_missing_call_id_fails_closed_and_expiry_cleans_up(env, fake):
    owner = TestClient(main.app)
    wid = call(owner).json()["watch_id"]
    token, = fake.desk._pending
    assert fake.desk.claim(token, "") is None
    assert fake.desk.claim(token, None) is None
    assert fake.desk.claim([], SID) is None
    fake.desk._expire(token)
    assert owner.post("/api/call/end", json={"watch_id": wid}).status_code == 404
    assert not fake.twilio.ended and not fake.desk._sids


def test_watch_expiry_enforced_without_another_call():
    hub = phone.WatchHub(ttl=0)
    hub.open("call", "owner")
    assert not hub.exists("call", "owner") and not hub._channels


def test_closing_while_replaying_backlog_keeps_the_final_record():
    async def run():
        hub = phone.WatchHub()
        hub.open("a")
        hub.publish("a", {"type": "call"})
        it = hub.subscribe("a")
        assert await anext(it) == {"type": "call"}
        hub.publish("a", {"type": "record"})
        hub.close("a")
        assert [e async for e in it] == [{"type": "record"}]

    asyncio.run(run())


@pytest.mark.parametrize("field", ["consent", "record"])
def test_call_permissions_are_booleans_and_validation_does_not_reflect_input(env, fake, field):
    r = call(TestClient(main.app), **{field: "yes", "k": "private-synthetic"})
    assert r.status_code == 422 and "private-synthetic" not in r.text and not fake.twilio.made


def test_provider_errors_are_private(env, fake):
    fake.twilio.fail = RuntimeError()
    fake.twilio.fail.msg = "private-synthetic"
    r = call(TestClient(main.app))
    assert r.status_code == 502 and "private-synthetic" not in r.text
    assert r.headers["cache-control"] == "no-store"


def test_smoke_watcher_sends_the_cookie_outside_the_url_and_omits_transcripts(monkeypatch, capsys):
    from contextlib import asynccontextmanager

    from scripts import call_smoke

    async def events():
        yield '{"type":"heard","text":"private-synthetic"}'

    @asynccontextmanager
    async def connect(url, *, additional_headers, **kwargs):
        assert url == "wss://demo.example/ws/watch?id=test"
        assert additional_headers == {"Cookie": "samjho_viewer=synthetic"}
        yield events()

    monkeypatch.setattr(call_smoke.websockets, "connect", connect)
    received = []
    asyncio.run(call_smoke.watch("https://demo.example", "test", received, "synthetic"))
    assert received[0]["type"] == "heard" and "private-synthetic" not in capsys.readouterr().out


def make_demo(root):
    folder = root / "synthetic"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text("{}")
    (folder / "events.jsonl").write_text('{"type":"call"}')
    (folder / "audio.wav").write_bytes(b"synthetic")


def assert_private(client):
    assert not client.get("/api/status").json()["replay"]["ready"]
    assert client.get("/api/replays").json() == []
    assert "replay" not in call(client).json()["detail"]
    for path in ("events", "audio"):
        r = client.get("/api/replays/synthetic/" + path)
        assert r.status_code == 404 and r.headers["cache-control"] == "no-store"


def test_even_local_playback_cannot_serve_the_private_store(monkeypatch):
    make_demo(recording.DEFAULT_DIR)
    client = TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 42000))
    monkeypatch.delenv("SAMJHO_REPLAY_DIR")
    assert_private(client)
    monkeypatch.setenv("SAMJHO_REPLAY_DIR", str(recording.DEFAULT_DIR))
    assert_private(client)


@pytest.mark.parametrize("host,peer,headers", [
    ("localhost", "192.0.2.1", {}), ("demo.example", "127.0.0.1", {}),
    ("localhost", "127.0.0.1", {"X-Forwarded-For": "127.0.0.1"}),
    ("localhost", "127.0.0.1", {"CF-Connecting-IP": "192.0.2.3"}),
])
def test_demo_replays_only_visible_on_direct_loopback(host, peer, headers):
    make_demo(recording.replay_dir())
    assert_private(TestClient(main.app, base_url="http://" + host, client=(peer, 42000), headers=headers))
    owner = TestClient(main.app, base_url="http://localhost", client=("::1", 42000))
    assert owner.get("/api/status").json()["replay"]["ready"]
    r = owner.get("/api/replays/synthetic/audio")
    assert r.content == b"synthetic" and r.headers["cache-control"] == "no-store"
