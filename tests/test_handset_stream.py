"""Exercise Twilio media framing with synthetic 8 kHz audio. No carrier or human speech."""

import asyncio
import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pipecat.frames.frames import (
    BotStoppedSpeakingFrame,
    InputAudioRawFrame,
    LLMContextUserTurnFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.serializers.twilio import TwilioFrameSerializer
from starlette.websockets import WebSocketState

from app import voice
from app.challenge import _OPENING, _REFERENCE
from app.record import verify_record
from app.sessions import make_session


@pytest.mark.parametrize("ending", ["given", "declined", "dropped", "broken output", "stuck output"])
def test_phone_audio_round_trip(monkeypatch, ending):
    replies = [*_OPENING["en"], "No" if ending == "declined" else _REFERENCE["en"]]
    session = make_session(lang="en", synthetic=True)
    messages = asyncio.Queue()
    incoming = base64.b64encode(b"\xff" * 160).decode()
    outgoing = []
    rates = []

    class Speech(FrameProcessor):
        Settings = SimpleNamespace

        def __init__(self, **kwargs):
            super().__init__()
            self.recognizer = "keyterms" in kwargs

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, TTSSpeakFrame):
                await self.push_frame(TTSStartedFrame())
                await self.push_frame(TTSAudioRawFrame(b"\0\x01" * 320, sample_rate=8000, num_channels=1))
                await self.push_frame(TTSStoppedFrame())
                return
            if self.recognizer and isinstance(frame, InputAudioRawFrame):
                rates.append(frame.sample_rate)
                reply = replies.pop(0)
                # Replace recognition only. The serializer, state machine and output are real.
                await self.push_frame(LLMContextUserTurnFrame(text=reply, timestamp="synthetic"))
                return
            await self.push_frame(frame, direction)
            if self.recognizer and isinstance(frame, BotStoppedSpeakingFrame) and replies:
                if session.state == "final_consent" and ending == "dropped":
                    await messages.put({"type": "websocket.disconnect"})
                else:
                    payload = json.dumps({"event": "media", "media": {"payload": incoming}})
                    await messages.put({"type": "websocket.receive", "text": payload})

    async def send(text):
        if session.state == "final_consent" and ending == "broken output":
            raise BrokenPipeError("syntheticPrivateMarker")
        if session.state == "final_consent" and ending == "stuck output":
            await asyncio.Event().wait()
        outgoing.append(json.loads(text))

    async def run():
        events = []
        hangup = AsyncMock()
        socket = SimpleNamespace(
            headers={}, client_state=WebSocketState.CONNECTED, application_state=WebSocketState.CONNECTED,
            close=AsyncMock(), send_text=send, send_bytes=AsyncMock(), receive=messages.get,
        )
        monkeypatch.setattr(voice, "make_session", lambda *args, **kwargs: session)
        monkeypatch.setattr(voice, "SarvamSTTService", Speech)
        monkeypatch.setattr(voice, "SarvamTTSService", Speech)
        monkeypatch.setattr(voice, "PHONE_WRITE_TIMEOUT", 0.1)
        monkeypatch.setattr(TwilioFrameSerializer, "_hang_up_call", hangup)
        task = asyncio.create_task(voice.run_phone_session(
            socket, lang="en", stream_sid="MZ_example", call_sid="CA_example", sarvam_key="synthetic",
            account_sid="AC_example", auth_token="synthetic", publish=events.append, time_limit=30,
        ))
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=6)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        hangup.assert_awaited_once()
        socket.close.assert_awaited_once()
        record, = [e["record"] for e in events if e["type"] == "record"]
        expected = ending if ending in ("given", "declined") else "incomplete"
        assert record["consent"] == expected and verify_record(record)
        assert rates == [8000] * (5 if expected == "incomplete" else 6)
        assert len(outgoing) >= 5
        assert all(frame["event"] == "media" and frame["streamSid"] == "MZ_example" for frame in outgoing)
        # A final silence packet can have a different size from the speech packets.
        lengths = [len(base64.b64decode(frame["media"]["payload"])) for frame in outgoing]
        assert lengths[:5] == [320] * 5  # 40 ms at 8 kHz after mu-law encoding.
        assert "syntheticPrivateMarker" not in str(events)

    asyncio.run(run())
