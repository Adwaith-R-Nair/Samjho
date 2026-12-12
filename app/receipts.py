"""A detached Ed25519 receipt for a sealed demo conversation.

Only Session._finish issues a receipt. Public verification accepts a separately obtained
key. No upload endpoint ever signs a document supplied by a browser.
"""
import base64
import json
import os
import threading

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from app.loan import Loan
from app.record import verify_record

_DOMAIN = b"Samjho receipt v1\n"


def _load_key():
    value = os.getenv("SAMJHO_SIGNING_KEY", "").strip()
    if not value:
        return Ed25519PrivateKey.generate(), "temporary"
    try:
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(value, validate=True)), "configured"
    except ValueError:
        # A misconfigured deployment should never claim to use its usual key.
        return None, "unavailable"


_issuer_lock = threading.Lock()
_key: Ed25519PrivateKey | None = None
key_mode: str | None = None


def configure_issuer() -> None:
    """Load once for the server. Importing the offline verifier needs no private settings."""
    global _key, key_mode
    with _issuer_lock:
        if key_mode is None:
            # Direct issuer users also honour the local settings file before choosing a key.
            from app import config  # noqa: F401

            _key, key_mode = _load_key()


def public_key() -> str:
    configure_issuer()
    return base64.b64encode(_key.public_key().public_bytes_raw()).decode("ascii") if _key else ""


def _message(document: dict) -> bytes:
    # A flat vocabulary of ASCII strings and whole numbers, identical in Python and browser JSON.
    return _DOMAIN + json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def issue(record: dict, loan: Loan, *, synthetic: bool) -> dict | None:
    configure_issuer()
    if _key is None or not verify_record(record) or record["loan_id"] != loan.loan_id:
        return None
    document = {
        "schema": 1, "mode": "synthetic" if synthetic else "live test",
        "seal": record["seal_sha256"], "language": record["language"],
        "decision": record["consent"] or "incomplete",
        "before": record["right_first_answer"], "after": record["right_after_samjho"],
        "sanctioned": loan.sanctioned, "fee": loan.processing_fee, "insurance": loan.insurance,
        "cash": loan.cash_in_hand, "weeks": loan.instalments, "weekly": loan.instalment,
        "total": loan.total_repayable,
    }
    signature = _key.sign(_message(document))
    return {"document": document, "signature": base64.b64encode(signature).decode("ascii")}


def verify(receipt: dict, trusted_key: str, record: dict | None = None) -> bool:
    """Validate the signature and optionally bind a full record to that exact signed seal."""
    try:
        if not isinstance(receipt, dict) or set(receipt) != {"document", "signature"}:
            return False
        doc = receipt["document"]
        if not isinstance(doc, dict) or doc.get("schema") != 1:
            return False
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(trusted_key, validate=True))
        key.verify(base64.b64decode(receipt["signature"], validate=True), _message(doc))
        return record is None or (isinstance(record, dict) and doc["seal"] == record.get("seal_sha256")
                                  and verify_record(record))
    except (InvalidSignature, AttributeError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return False
