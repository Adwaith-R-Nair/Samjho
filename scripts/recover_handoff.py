"""Check one full session seal from the operator's terminal. No browser or server."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.recovery import lookup

_GUIDANCE = {
    "protect": "Independent grievance officer only. Keep the separate concern confidential.",
    "file": "File the check only.",
    "stop": "Stop. Do not continue the request.",
    "clarify": "Keep unresolved issues with an independent reviewer.",
    "close": "Respect the refusal and close the request.",
    "wait": "Wait for the person to return.",
}


def main() -> int:
    result = lookup(sys.argv[1]) if len(sys.argv) == 2 else None
    if result is None:
        print("UNAVAILABLE | Stop and reconcile independently. No contact or approval.")
        return 1
    decision, step = result["decision"], result["step"]
    print(f"At close | {result['channel']} | {decision} | {step}")
    if step == "protect" and decision in ("NO", "LATER"):
        print(_GUIDANCE["close" if decision == "NO" else "wait"])
    print(_GUIDANCE[step], "No contact or approval.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
