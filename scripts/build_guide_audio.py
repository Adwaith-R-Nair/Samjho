"""Render only the public sample explanations. No microphone, calls or recordings.

Run with --generate to use the configured Sarvam account and local ffmpeg.
The app and tests never run this builder. Already generated clips are reused.
"""
import argparse
import base64
import subprocess
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import load_settings
from app.guide import CLIPS, TOPICS, answer, clip_name
from app.loan import LOANS
from app.payment_month import STAGES, exercise
from app.wording import scripts

SPEAKERS = {"hi": "kavya_hi_conversational", "en": "ishita_en_customer", "ml": "kavya_hi_conversational"}


def prompts() -> dict:
    clips = {}
    for loan in LOANS.values():
        for stage in STAGES:
            for lang, text in exercise(loan, stage)[1].items():
                clips[clip_name(lang, text)] = (lang, text)
        for topic in TOPICS:
            for lang, text in answer(topic, loan).items():
                clips[clip_name(lang, text)] = (lang, text)
    for lang in ("en", "hi"):
        for pair in scripts(lang).values():
            for text in pair:
                clips[clip_name(lang, text)] = (lang, text)
    return clips


def synthesize(client: httpx.Client, lang: str, text: str) -> bytes:
    response = client.post("https://api.sarvam.ai/text-to-speech", json={
        "text": text, "target_language_code": lang + "-IN", "speaker": SPEAKERS[lang],
        "model": "bulbul:v4-flash", "speech_sample_rate": 24000,
    })
    response.raise_for_status()
    wav = base64.b64decode(response.json()["audios"][0], validate=True)
    if not wav.startswith(b"RIFF"):
        raise ValueError("Unexpected audio format")
    return subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "wav", "-i", "pipe:0",
         "-map_metadata", "-1", "-ac", "1", "-b:a", "48k", "-f", "mp3", "pipe:1"],
        input=wav, check=True, capture_output=True, timeout=30,
    ).stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="Use Sarvam credits to generate missing samples")
    args = parser.parse_args()
    pending = {file: pair for file, pair in prompts().items() if not (CLIPS / file).exists()}
    print(f"{len(pending)} clips missing, {sum(len(t) for _, t in pending.values())} characters")
    if not pending or not args.generate:
        return int(bool(pending))
    key = load_settings().sarvam_api_key
    if not key:
        print("Set SARVAM_API_KEY to generate samples.")
        return 2
    CLIPS.mkdir(exist_ok=True)
    with httpx.Client(headers={"api-subscription-key":key}, timeout=30) as client:
        for i, (file, (lang, text)) in enumerate(pending.items(), 1):
            try:
                data = synthesize(client, lang, text)
                if len(data) < 2048:
                    raise ValueError("Missing audio")
                with (CLIPS / file).open("xb") as output:
                    output.write(data)
            except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError,
                    subprocess.SubprocessError) as error:
                print(f"Could not generate {file} ({type(error).__name__}).")
                return 1
            print(f"Rendered {i} of {len(pending)} ({lang})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
