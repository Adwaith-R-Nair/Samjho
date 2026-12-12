"""Count fact checks in the same scoped, in-memory queue as the lender screen."""

from app import records
from app.loan import FACTS


def _group(rows: list[dict]) -> dict:
    facts = {}
    for key in FACTS:
        first_right = repaired = prompted = unresolved = never_asked = 0
        for row in rows:
            fact = row["facts"][key]
            if fact["first"] == "not asked":
                # No recorded check. The call may have ended mid-question.
                never_asked += 1
            elif fact["first"] == "green":
                first_right += 1
            elif fact["status"] != "green":
                unresolved += 1
            elif fact["rounds"]:
                repaired += 1
            else:
                # One answer can correct two figures before the second is explained again.
                prompted += 1
        asked = len(rows) - never_asked
        facts[key] = {
            "asked": asked, "first_right": first_right, "missed": asked - first_right,
            "repaired": repaired, "prompted": prompted, "unresolved": unresolved, "never_asked": never_asked,
        }

    # Prefer more outstanding gaps on ties, then use the normal teach-back order.
    focus = max(FACTS, key=lambda key: (facts[key]["missed"], facts[key]["unresolved"]))
    return {"sessions": len(rows), "facts": facts, "focus": focus if facts[focus]["missed"] else None}


def overview(viewer: str | None) -> dict:
    # Reuse the queue's access policy and full 500-row bound. No record or identifier is returned.
    rows = records.overview(viewer, limit=500)["rows"]
    return {
        "live": _group([row for row in rows if row["label"] == "LIVE TEST"]),
        "synthetic": _group([row for row in rows if row["label"] == "SYNTHETIC"]),
    }
