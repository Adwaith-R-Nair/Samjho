"""Fail closed for public web assets and for practice sessions."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main, recording


@pytest.mark.parametrize("query", ["lab=1&record=1","lab=1&guide=1","lab=1&loan=SAMPLE-JLG-30000","lab=1&lang=fr","lab=2"])
def test_no_mixed_practice_on_websocket(query):
    with pytest.raises(WebSocketDisconnect), TestClient(main.app).websocket_connect("/ws/browser?" + query):
        pytest.fail("Practice cannot be recorded or combined")


def test_no_recording_to_a_public_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(recording, "DEFAULT_DIR", tmp_path / "replays")
    recorder = recording.Recorder(SimpleNamespace(id="sample"), "browser")
    recorder.event({"type":"heard","text":"synthetic"})
    assert recorder.save(tmp_path / "web" / "nested") is None
    assert not (tmp_path / "web").exists()


@pytest.mark.parametrize("file", ["manifest.json","events.jsonl","audio.wav","secret.mp3",".env"])
def test_static_mount_never_serves_a_recording(tmp_path, file):
    from fastapi import FastAPI

    (tmp_path / file).write_text("dummy", encoding="utf8")
    app = FastAPI()
    app.mount("/static", main.PublicAssets(directory=tmp_path))
    assert TestClient(app).get("/static/" + file).status_code == 404


def test_stand_in_asset_still_accessible():
    assert TestClient(main.app).head("/static/audio/her-teachback.m4a").status_code == 200


def test_lab_mic_uses_only_challenge(monkeypatch):
    from app import voice
    from app.challenge import VoiceChallenge

    seen = []

    def build(socket, session, *args, **kwargs):
        assert kwargs["recorder"] is None
        seen.append(session)
        return None, None

    async def run(worker):
        return None

    monkeypatch.setenv("SARVAM_API_KEY", "dummy")
    monkeypatch.setattr(voice, "build_worker", build)
    monkeypatch.setattr(voice, "run_worker", run)
    client = TestClient(main.app)
    client.get("/api/status")
    with client.websocket_connect("/ws/browser?lab=1&lang=ml"):
        pass
    g, = seen
    assert isinstance(g, VoiceChallenge) and g.lang == "ml"
    assert g.abandon("test") == [] and g.done
