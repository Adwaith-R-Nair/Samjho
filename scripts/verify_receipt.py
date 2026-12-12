"""Verify a receipt offline with a public key obtained independently from the issuer."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.receipts import verify


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--key", type=Path, required=True, help="Trusted issuer public key, base64 text file")
    parser.add_argument("--record", type=Path, help="Optional full session record to match against the receipt")
    args = parser.parse_args()
    try:
        doc = json.loads(args.receipt.read_text(encoding="utf-8"))
        key = args.key.read_text(encoding="ascii").strip()
        record = json.loads(args.record.read_text(encoding="utf-8")) if args.record else None
        ok = (not args.record or isinstance(record, dict)) and verify(doc, key, record)
    except (OSError, ValueError, RecursionError):
        ok = False
    print("VALID" if ok else "UNVERIFIED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
