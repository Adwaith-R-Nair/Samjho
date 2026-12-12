"""Speech rehearsals should be actionable without writing transcripts or provider details."""
import pytest

from app import examples, receipts
from scripts.pilot_smoke import check, diagnostics


def test_completed_walkthrough_diagnostics_are_checks_only():
    events = [e for turn in examples.malayalam() for e in turn]
    result = {"events": events, "closed": "clean", "bot_audio": b"synthetic audio"}
    key = receipts.public_key()
    report = diagnostics(result, key)
    assert check("malayalam", result, key)
    assert report["verified"] and report["clean_close"] and report["sealed"]
    assert report["decision"] == "declined" and (report["first"], report["final"]) == (4, 5)
    assert key not in str(report) and "synthetic audio" not in str(report)
    assert "cash_in_hand" in dict(report["grades"])
    for event in events:
        if event["type"] == "heard":
            assert event["text"] not in str(report)


@pytest.mark.parametrize("closed", [None, "error provider-details"])
def test_early_close_diagnostics_show_last_phase_only(closed):
    result = {"events": [{"type": "state", "state": "check"},
                         {"type": "heard", "text": "private-answer"},
                         {"type": "fact", "fact": "total", "status": "red", "quote": "private-answer"}],
              "closed": closed, "bot_audio": b"voice"}
    assert diagnostics(result, "test") == {
        "states": ["check"], "heard_turns": 1, "grades": [("total", "red")],
        "clean_close": False, "sealed": False,
    }
    assert not check("malayalam", result, "test")
