"""Local fake sockets for a synthetic speech rehearsal. Never opens a connection."""
import asyncio
import json

import pytest

from scripts import pilot_smoke, voice_smoke


class LocalSocket:
    def __init__(self, mode):
        self.mode = mode
        self.pipe = asyncio.Queue()
        self.released = False

    async def __aenter__(self):
        await self.pipe.put(json.dumps({"type": "state", "state": "consent"}))
        if self.mode != "missing greeting":
            await self.pipe.put(bytes(640))
        return self

    async def __aexit__(self, *args):
        self.released = True

    async def send(self, data):
        if data[0] != 1:
            return
        await self.pipe.put(json.dumps({"type": "heard", "text": "synthetic-mark"}))
        if self.mode == "complete":
            await self.pipe.put(bytes(640))
            await self.pipe.put(None)
        if self.mode == "dropped":
            await self.pipe.put(None)

    def __aiter__(self):
        return self

    async def __anext__(self):
        packet = await self.pipe.get()
        if packet is None:
            raise StopAsyncIteration
        return packet


@pytest.mark.parametrize("mode, failure, attempts, replies", [
    ("missing greeting", "greeting timeout", 0, 0),
    ("missing reply", "reply timeout", 1, 0),
    ("dropped", None, 1, 0),
    ("complete", None, 1, 1),
])
def test_synthetic_probe_reports_progress_and_always_releases_the_socket(
        monkeypatch, mode, failure, attempts, replies):
    peer = LocalSocket(mode)
    monkeypatch.setattr(voice_smoke.websockets, "connect", lambda *args, **kwargs: peer)
    monkeypatch.setattr(voice_smoke, "QUIET_SECS", 0.01)
    monkeypatch.setattr(voice_smoke, "AUDIO_WAIT_SECS", 0.2)

    async def run():
        # An ordinary reply follows the last frame. A drop can happen with
        # unsent audio still in the queue and must not strand the sender.
        chunks = 10 if mode == "dropped" else 1
        return await asyncio.wait_for(voice_smoke.converse(
            1234, ["synthetic"], [bytes([1]) * voice_smoke.CHUNK * chunks]), 3)

    result = asyncio.run(run())
    assert peer.released
    report = pilot_smoke.diagnostics(result, "not-a-key")
    assert "synthetic-mark" not in str(report)
    assert report["failure"] == failure
    assert report["attempted_turns"] == attempts
    assert report["reply_audio_count"] == replies
    if mode == "missing greeting":
        assert report["first_audio_ms"] is None
    else:
        assert report["first_audio_ms"] >= 0
    if mode == "complete":
        assert report["slowest_reply_ms"] >= 0 and report["clean_close"]
    else:
        assert report["slowest_reply_ms"] is None


def test_a_clean_close_does_not_hide_a_missing_spoken_answer():
    events = [{"type": "guide", "intent": intent} for intent in ("start", "compare", "late", "stop")]
    result = {"events": events, "closed": "clean", "bot_audio": bytes(640),
              "attempted_turns": 3, "first_audio_ms": 850, "client_latency": [1300, 2200]}
    assert not pilot_smoke.check("guide", result, "")
    result["client_latency"].append(1450)
    assert pilot_smoke.check("guide", result, "")
    report = pilot_smoke.diagnostics(result, "")
    assert report["first_audio_ms"] == 850 and report["slowest_reply_ms"] == 2200
    assert report["reply_audio_count"] == report["attempted_turns"] == 3
