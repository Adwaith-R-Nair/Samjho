"""Synthetic conversations run through the real engine, with no provider calls."""

import json
from pathlib import Path

from app.flow import Session
from app.malayalam import MalayalamSession, example_steps

SEED_FILE = Path(__file__).with_name("seed_scenarios.json")


def scenarios(path: Path = SEED_FILE) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {s["id"]: s for s in data["scenarios"]}


def malayalam() -> list[list[dict]]:
    session = MalayalamSession(synthetic=True)
    turns = [session.start()]
    turns.extend(session.hear(text) for text in example_steps())
    if not session.done:
        raise ValueError("Incomplete Malayalam example")
    return turns


def run(scenario: dict, lang: str = "hi", *, script: str = "deva") -> list[list[dict]]:
    session = Session(lang=lang, synthetic=True)
    turns = [session.start()]
    for step in scenario["steps"]:
        if "abandon" in step:
            turns.append(session.abandon(step["abandon"]))
        else:
            turns.append(session.hear(step[script]))
    if not session.done:
        raise ValueError("Incomplete synthetic scenario")
    return turns
