"""Bounded, process-local review queue. Only derived summaries cross the review API."""

import logging
import re
import threading
import time
from collections import deque
from copy import deepcopy
from pathlib import Path

from app.record import verify_record

_items = deque(maxlen=500)
_lock = threading.Lock()
_decisions = {
    "given": "YES", "declined": "NO", "deferred": "LATER", "later": "LATER",
    "not_given": "NOT SEALED", "not_started": "NOT STARTED",
}
_notes = {
    "HOLD_REVIEW": "Grievance officer only",
    "AFFORDABILITY_REVIEW": "Discuss affordability before proceeding",
    "CALLBACK": "Offer a private callback",
}


def add(record, *, label="LIVE TEST", channel="typed", borrower="", viewer="", scenario=""):
    """Keep display metadata outside the seal and never store an unmasked phone number."""
    item = {
        "record": deepcopy(record), "label": label, "channel": channel, "scenario": scenario,
        "borrower": borrower if re.fullmatch(r"\+91X{6}[0-9]{4}", borrower) else "",
        "viewer": viewer, "at": time.time(),
    }
    with _lock:
        if scenario and any(i["scenario"] == scenario for i in _items):
            return False
        _items.appendleft(item)
    return True


def _visible(viewer):
    # None means a trusted reviewer. An absent browser cookie never grants access to live tests.
    with _lock:
        return [i for i in _items if viewer is None or i["label"] == "SYNTHETIC"
                or (viewer and viewer == i["viewer"])]


def _action(decision, flags, pending, clear):
    if "HOLD_REVIEW" in flags:
        return "Hold the case and keep the report private."
    if decision == "NO":
        return "Respect the refusal. Close the request."
    if decision == "LATER":
        return "Leave the decision open. Wait for her to return."
    if "AFFORDABILITY_REVIEW" in flags:
        return "Check whether the repayments are manageable."
    if "CALLBACK" in flags:
        return "Check for a safe time to finish the missing checks."
    if pending:
        return "Answer the outstanding loan questions before proceeding."
    if clear:
        return "All five facts are clear and she agreed. This is not a loan approval."
    return "No clear agreement. Do not proceed."


def needs_review(record: dict) -> bool:
    """State at close, shared with the receipt. Reasons stay in the private record."""
    return (record["consent"] != "given" or record["understood_all"] is not True
            or bool(record["questions_for_lender"])
            or any(entry["kind"] == "case" for entry in record["entries"]))


def row(item):
    rec = item["record"]
    start = rec["entries"][0]
    # A typed proposal ID can contain arbitrary text. Display the statement hash instead.
    proposal = ("Typed KFS · " + start["kfs_sha256"][:12]
                if start.get("loan_source") == "typed" else "KFS " + rec["loan_id"])
    flags = list(dict.fromkeys(e["case"] for e in rec["entries"] if e["kind"] == "case"))
    decision = _decisions.get(rec["consent"], "INCOMPLETE")
    pending = len(rec["questions_for_lender"])
    clear = not needs_review(rec)
    return {
        **{k: item[k] for k in ("label", "channel", "borrower", "at", "scenario")},
        "session_id": rec["session_id"], "seal": rec["seal_sha256"][:16],
        "proposal": proposal,
        "first": rec["right_first_answer"], "after": rec["right_after_samjho"],
        "facts": {k: {"first": rec["first_answer"][k], "status": fact["status"],
                      "rounds": fact["explained_again"]} for k, fact in rec["facts"].items()},
        "decision": decision, "flags": flags, "pending": pending,
        "flag_notes": [_notes.get(f, "Manual review") for f in flags],
        "status": "Clear" if clear else "Needs a person",
        "action": _action(decision, flags, pending, clear),
    }


def overview(viewer, case="", limit=100):
    items = _visible(viewer)
    synthetic = sum(i["label"] == "SYNTHETIC" for i in items)
    rows = []
    for item in items:
        summary = row(item)
        if not case or case in summary["flags"]:
            rows.append(summary)
        if len(rows) >= limit:
            break
    return {"rows": rows, "total": len(items), "synthetic": synthetic, "live": len(items) - synthetic}


def verify(session_id, viewer=None):
    for item in _visible(viewer):
        rec = item["record"]
        if rec["session_id"] == session_id:
            return {"valid": verify_record(rec), "seal": rec["seal_sha256"][:16]}
    return None


def seed(path: Path | None = None):
    from app import examples

    count = 0
    try:
        scenarios = examples.scenarios(path or examples.SEED_FILE)
    except (OSError, ValueError, KeyError, TypeError):
        logging.getLogger(__name__).warning("Review examples unavailable")
        return count
    for sc in scenarios.values():
        try:
            rec = examples.run(sc)[-1][-1]["record"]
            count += add(rec, label="SYNTHETIC", channel=sc["channel"], borrower=sc["masked"], scenario=sc["id"])
        except (ValueError, RuntimeError, KeyError, IndexError, TypeError):
            logging.getLogger(__name__).warning("Could not load a review example")
    return count


def clear():
    with _lock:
        _items.clear()
