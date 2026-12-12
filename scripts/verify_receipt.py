"""Verify a receipt offline with a public key obtained independently from the issuer."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.receipts import verify


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--key", type=Path, required=True, help="Trusted issuer public key, base64 text file")
    parser.add_argument("--record", type=Path, help="Optional full session record to match against the receipt")
    args = parser.parse_args()
    try:
        if args.receipt.stat().st_size > 16 * 1024:
            raise ValueError("Receipt too large")
        doc = json.loads(args.receipt.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
        key = args.key.read_text(encoding="ascii").strip()
        record = json.loads(args.record.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields) if args.record else None
        ok = (not args.record or isinstance(record, dict)) and verify(doc, key, record)
        if ok:
            review = doc["document"].get("review_needed")
            status = "Review status unavailable" if review is None else "Needs a person" if review else "Clear"
            # Keep the machine-readable stdout token stable.
            print(f"At close | {status}", file=sys.stderr)
    except (OSError, ValueError, RecursionError):
        ok = False
    print("VALID" if ok else "UNVERIFIED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
