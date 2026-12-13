"""Run a synthetic V2 browser audio check. Requires --live and Sarvam credits.

Only public prompts are supported. No real phone call, microphone or recording.
"""
import argparse
import asyncio
import contextlib
import io
import os
import socket
import subprocess
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import load_settings
from app.malayalam import example_steps
from app.receipts import verify
from scripts.voice_smoke import converse, synthesise, wait_for_server

INVEST_PROMPTS = {
    "invest-ml": ["മാസം രണ്ടായിരം രൂപ", "വിപണി ഇടിഞ്ഞാൽ", "ബജറ്റ്", "ചോദ്യം ചോദിക്കൂ",
                  "ഇല്ല", "കൂടുതൽ യൂണിറ്റ്", "നിർത്തൂ"],
    "invest": ["Invest two thousand a month.", "Market crash.", "Check my budget.",
               "Quiz me.", "No.", "More units.", "Stop."],
    "invest-hi": ["हर महीने दो हजार रुपये लगाओ।", "गिरावट दिखाओ।", "बजट बताओ।",
                  "सवाल पूछो।", "नहीं।", "ज़्यादा यूनिट।", "बंद करो।"],
}
INVEST_INTENTS = ["start", "compare", "crash", "budget", "risk", "correct", "complete", "stop"]


def _check_invest(result: dict) -> bool:
    """Require the greeting, seven audible replies and the exact practice sequence."""
    events = result["events"]
    if any(e["type"] in ("record", "heard", "case", "error") for e in events):
        return False
    steps = [e for e in events if e["type"] == "invest"]
    dialogue = [e["type"] for e in events if e["type"] in ("invest", "say")]
    return (
        result.get("first_audio_ms") is not None
        and result.get("attempted_turns") == len(INVEST_INTENTS) - 1
        and dialogue == ["invest", "say"] * len(INVEST_INTENTS)
        and all(e.get("text", "").strip() for e in events if e["type"] == "say")
        and [e.get("intent") for e in steps] == INVEST_INTENTS
        and all(e.get("plan", {}).get("amount") == (1000 if i == 0 else 2000)
                and e["plan"].get("shock") is (i >= 2)
                and e.get("finished") is (i == len(steps) - 1)
                for i, e in enumerate(steps))
    )


def check(mode: str, result: dict, key: str) -> bool:
    events = result["events"]
    if not result["bot_audio"] or result["closed"] != "clean" or result.get("failure"):
        return False
    if "attempted_turns" in result and result["attempted_turns"] != len(result["client_latency"]):
        return False
    if mode in INVEST_PROMPTS:
        return _check_invest(result)
    if mode == "month":
        steps = [e["month"] for e in events if e.get("month")]
        return ([s["stage"] for s in steps] == ["first", "second", "done"]
                and [s.get("result") for s in steps[1:]] == ["matched", "matched"]
                and [s["balance"] for s in steps[1:]] == [120, -975]
                and all(e["type"] not in ("record", "heard") for e in events))
    if mode == "guide":
        intents = [e["intent"] for e in events if e["type"] == "guide"]
        return intents == ["start", "compare", "late", "stop"] and all(e["type"] != "record" for e in events)
    if mode == "lab":
        trials = [e["result"]["trial"] for e in events if e["type"] == "challenge" and e["result"]]
        return (len(trials) == 2 and trials[0]["can_follow_up"] and trials[1]["consent"] == "declined"
                and all(e["type"] not in ("record", "heard") for e in events))
    final = [e for e in events if e["type"] == "record"]
    if len(final) != 1:
        return False
    record = final[0]["record"]
    return (record["language"] == "ml" and record["consent"] == "declined"
            and record["right_first_answer"] == 4 and record["right_after_samjho"] == 5
            and verify(final[0]["receipt"], key, record))


def diagnostics(result: dict, key: str, *, invest: bool = False) -> dict:
    """Report the synthetic path without provider errors, personal words, audio or keys."""
    events = result["events"]
    end = next((e for e in events if e["type"] == "record"), None)
    report = {
        "clean_close": result["closed"] == "clean",
        "heard_turns": sum(e["type"] == "heard" for e in events),
        "sealed": end is not None,
    }
    if "attempted_turns" in result:
        replies = result["client_latency"]
        report.update(first_audio_ms=result["first_audio_ms"], attempted_turns=result["attempted_turns"],
                      reply_audio_count=len(replies), slowest_reply_ms=max(replies, default=None),
                      failure=result.get("failure"))
    if invest:
        # Never print unexpected payloads, including a stray loan record or transcript.
        if report.get("failure") not in (None, "greeting timeout", "reply timeout", "send timeout", "playback timeout"):
            report["failure"] = "unexpected failure"
        report["invest_steps"] = [e["intent"] if e.get("intent") in INVEST_INTENTS else "unexpected"
                                  for e in events if e["type"] == "invest"]
        return report
    report["states"] = [e["state"] for e in events if e["type"] == "state"]
    report["grades"] = [(e["fact"], e["status"]) for e in events if e["type"] == "fact"]
    guide_steps = [(e.get("intent"), e.get("month", {}).get("stage"), e.get("month", {}).get("result"))
                   for e in events if e["type"] == "guide"]
    if guide_steps:
        report["guide_steps"] = guide_steps
    if end is not None:
        record = end["record"]
        report.update(decision=record["consent"], first=record["right_first_answer"],
                      final=record["right_after_samjho"], verified=verify(end.get("receipt"), key, record))
    return report


async def run(mode: str) -> bool:
    api_key = load_settings().sarvam_api_key
    if not api_key:
        raise ValueError("Speech service not configured")
    invest = mode in INVEST_PROMPTS
    language = {"malayalam": "ml", "invest-hi": "hi", "invest-ml": "ml"}.get(mode, "en")
    prompts = {"malayalam":example_steps(), "guide":["Compare both loans", "What if I miss one week?", "Stop"],
               "month":["Test me.", "I have enough.", "I fall short.", "Stop."],
               "lab":["I was told to say yes.", "No, I do not want the loan."], **INVEST_PROMPTS}[mode]
    pcm = [await asyncio.to_thread(synthesise, text, api_key, language + "-IN") for text in prompts]
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = await asyncio.to_thread(subprocess.Popen,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
         "--port", str(port), "--no-access-log"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={**os.environ, "CALLS_ENABLED":"false", "RECORDING_ENABLED":"false",
             "SAMJHO_REVIEW_KEY":"", "SAMJHO_REVIEW_DIR":"",
             "GOOGLE_API_KEY":" ", "SAMJHO_SIGNING_KEY":" ", "PYTHONIOENCODING":"utf-8"})
    try:
        await wait_for_server(port, process)
        key = ""
        if not invest:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"http://127.0.0.1:{port}/api/receipt-key")
            key = response.json()["key"]
        with contextlib.redirect_stdout(io.StringIO()):
            result = await asyncio.wait_for(converse(port, prompts, pcm, lang=language, invest=invest,
                                                    guide=mode in ("guide", "month"), lab=mode == "lab"), timeout=280)
        print("Returned audio seconds", round(len(result["bot_audio"]) / 32000, 2))
        print("Synthetic path", diagnostics(result, key, invest=invest))
        return check(mode, result, key)
    finally:
        process.terminate()
        await asyncio.to_thread(process.wait, 10)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["malayalam", "guide", "lab", "month", *INVEST_PROMPTS])
    parser.add_argument("--live", action="store_true", required=True, help="Use the configured speech service")
    args = parser.parse_args()
    try:
        passed = asyncio.run(run(args.mode))
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - keep provider diagnostics out of the terminal
        print("Speech check unavailable", type(exc).__name__)
        return 2
    print("PASS" if passed else "FAIL", args.mode)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
