"""Exercise the opt-in speech rehearsal without credentials, live services or recordings."""
import asyncio
import json
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from app.invest import SipPractice
from scripts import pilot_smoke, voice_smoke


class PracticeSocket:
    """A one-frame synthetic microphone signal selects the next known question."""

    def __init__(self, lang, prompts):
        self.practice = SipPractice(lang)
        self.prompts = prompts
        self.messages = asyncio.Queue()
        self.released = False

    def queue(self, events):
        for event in events:
            self.messages.put_nowait(json.dumps(event))
        self.messages.put_nowait(bytes(voice_smoke.CHUNK))
        if self.practice.done:
            self.messages.put_nowait(None)

    async def __aenter__(self):
        self.queue(self.practice.start())
        return self

    async def __aexit__(self, *args):
        self.released = True

    async def send(self, pcm):
        if pcm[0]:
            self.queue(self.practice.hear(self.prompts[pcm[0] - 1]))

    def __aiter__(self):
        return self

    async def __anext__(self):
        message = await self.messages.get()
        if message is None:
            raise StopAsyncIteration
        return message


@pytest.mark.parametrize("mode,lang,prompts", [
    ("invest-ml", "ml", ["മാസം രണ്ടായിരം രൂപ", "വിപണി ഇടിഞ്ഞാൽ", "ബജറ്റ്", "ചോദ്യം ചോദിക്കൂ",
                        "ഇല്ല", "കൂടുതൽ യൂണിറ്റ്", "നിർത്തൂ"]),
    ("invest", "en", ["Invest two thousand a month.", "Market crash.", "Check my budget.",
                      "Quiz me.", "No.", "More units.", "Stop."]),
    ("invest-hi", "hi", ["हर महीने दो हजार रुपये लगाओ।", "गिरावट दिखाओ।", "बजट बताओ।",
                         "सवाल पूछो।", "नहीं।", "ज़्यादा यूनिट।", "बंद करो।"]),
])
def test_opt_in_command_routes_each_prompt_and_reads_all_replies(monkeypatch, capsys, mode, lang, prompts):
    peer = PracticeSocket(lang, prompts)
    process = Mock()
    create = Mock(return_value=process)
    connect = Mock(return_value=peer)
    spoken = []

    def local_speech(text, _key, language):
        spoken.append((text, language))
        return bytes([len(spoken)])

    monkeypatch.setattr(pilot_smoke, "load_settings", lambda: SimpleNamespace(sarvam_api_key="synthetic-key"))
    monkeypatch.setattr(pilot_smoke, "synthesise", local_speech)
    monkeypatch.setattr(pilot_smoke, "subprocess", SimpleNamespace(Popen=create, DEVNULL=-3))
    monkeypatch.setattr(pilot_smoke, "wait_for_server", AsyncMock())
    monkeypatch.setattr(pilot_smoke.httpx, "AsyncClient", lambda: pytest.fail("Unexpected HTTP request"))
    monkeypatch.setattr(voice_smoke.websockets, "connect", connect)
    monkeypatch.setattr(voice_smoke, "QUIET_SECS", 0.01)
    monkeypatch.setattr(sys, "argv", ["pilot_smoke.py", mode, "--live"])

    assert pilot_smoke.main() == 0
    assert spoken == [(prompt, lang + "-IN") for prompt in prompts]
    query = parse_qs(urlsplit(connect.call_args.args[0]).query)
    assert query == {"invest": ["1"], "lang": [lang], "guide": ["0"], "lab": ["0"], "record": ["0"]}
    assert create.call_args.kwargs["env"]["RECORDING_ENABLED"] == "false"
    assert create.call_args.kwargs["env"]["CALLS_ENABLED"] == "false"
    assert peer.practice.plan.amount == 2000 and peer.practice.done and peer.released
    process.terminate.assert_called_once()
    process.wait.assert_called_once()
    output = capsys.readouterr().out
    assert f"PASS {mode}" in output and "'reply_audio_count': 7" in output
    assert "synthetic-key" not in output and all(prompt not in output for prompt in prompts)
    assert "Two fictional" not in output and "दो काल्पनिक" not in output


@pytest.mark.parametrize("mode", ["invest", "invest-hi", "invest-ml"])
def test_no_service_access_without_live_flag(monkeypatch, mode):
    monkeypatch.setattr(sys, "argv", ["pilot_smoke.py", mode])
    monkeypatch.setattr(pilot_smoke, "load_settings", lambda: pytest.fail("Live check must be explicit"))
    with pytest.raises(SystemExit) as error:
        pilot_smoke.main()
    assert error.value.code == 2


@pytest.mark.parametrize("extra", [{"record": True}, {"guide": True}, {"lab": True}, {"lang": "de"}])
def test_mixed_modes_rejected_before_connection(monkeypatch, extra):
    monkeypatch.setattr(voice_smoke.websockets, "connect", lambda *a, **kw: pytest.fail("Unexpected socket"))
    with pytest.raises(ValueError):
        asyncio.run(voice_smoke.converse(1234, [], [], invest=True, **extra))


@pytest.fixture
def result():
    practice = SipPractice("en")
    events = practice.start()
    for prompt in pilot_smoke.INVEST_PROMPTS["invest"]:
        events.extend(practice.hear(prompt))
    return {"events": events, "bot_audio": b"synthetic", "closed": "clean", "first_audio_ms": 250,
            "attempted_turns": 7, "client_latency": [100] * 7, "failure": None}


@pytest.mark.parametrize("tamper", [
    lambda r: r.update(closed="error"), lambda r: r.update(bot_audio=b""),
    lambda r: r.update(first_audio_ms=None), lambda r: r.update(failure="reply timeout"),
    lambda r: r["client_latency"].pop(), lambda r: r.update(attempted_turns=6, client_latency=[10] * 6),
    lambda r: r["events"].append({"type": "heard"}), lambda r: r["events"].append({"type": "record"}),
    lambda r: r["events"].append({"type": "case"}), lambda r: r["events"].pop(),
    lambda r: r["events"][2]["plan"].update(amount=1000), lambda r: r["events"][4]["plan"].update(shock=False),
    lambda r: r["events"][6].update(intent="clarify"), lambda r: r["events"][-1].update(text=" "),
    lambda r: r["events"][-2].update(finished=False),
])
def test_false_positive_paths_are_rejected(result, tamper):
    assert pilot_smoke.check("invest", result, "")
    tamper(result)
    assert not pilot_smoke.check("invest", result, "")


def test_unexpected_payloads_are_never_reported(result):
    result["events"].extend([
        {"type": "record", "record": {"consent": "synthetic-marker"}},
        {"type": "heard", "text": "synthetic-marker"},
        {"type": "invest", "intent": "synthetic-marker"},
        {"type": "state", "state": "synthetic-marker"},
    ])
    result["failure"] = "synthetic-marker"
    report = pilot_smoke.diagnostics(result, "synthetic-marker", invest=True)
    assert report["sealed"] and report["heard_turns"] == 1
    assert report["invest_steps"][-1] == "unexpected"
    assert "synthetic-marker" not in str(report)
