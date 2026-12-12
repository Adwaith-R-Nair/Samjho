"""A detached Ed25519 receipt for a sealed demo conversation.

Only Session._finish issues a receipt. Public verification accepts a separately obtained
key. No upload endpoint ever signs a document supplied by a browser.
"""
import base64
import json
import os
import re
import threading

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from app.loan import SAMPLE_LOAN, Loan, loan_fields
from app.record import verify_record
from app.records import needs_review

_FIGURES = {
    "sanctioned": "sanctioned", "fee": "processing_fee", "insurance": "insurance",
    "cash": "net_disbursed", "weekly": "instalment", "weeks": "instalments", "total": "total_repayable",
}
_FIELDS = {"schema", "mode", "seal", "decision", "language", "before", "after", *_FIGURES}
_DECISIONS = {"given", "declined", "deferred", "later", "not_given", "stopped", "incomplete", "not_started"}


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
    # Flat ASCII fields with whole numbers and a Boolean, identical to web/proof.js.
    domain = f"Samjho receipt v{document['schema']}\n"
    return (domain + json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)).encode("ascii")


def _valid(doc: dict) -> bool:
    schema = doc.get("schema")
    if type(schema) is not int or schema not in (1, 2):
        return False
    if schema == 2 and type(doc.get("review_needed")) is not bool:
        return False
    return (
        doc.keys() == (_FIELDS if schema == 1 else _FIELDS | {"review_needed"})
        and doc["mode"] in ("live test", "synthetic")
        and doc["language"] in ("en", "hi", "ml")
        and doc["decision"] in _DECISIONS
        and re.fullmatch("[0-9a-f]{64}", doc["seal"]) is not None
        and all(type(doc[k]) is int and 0 <= doc[k] <= 5 for k in ("before", "after"))
        and all(type(doc[k]) is int and 0 < doc[k] <= 99_999_999 for k in _FIGURES)
        and doc["cash"] + doc["fee"] + doc["insurance"] == doc["sanctioned"]
        and doc["weekly"] * doc["weeks"] == doc["total"]
    )


def _project(record: dict, mode: str, schema: int, loan: Loan | None = None) -> dict | None:
    """Rebuild the signed view of a verified record. Mode is an issuer label outside the log."""
    start = record["entries"][0]
    # A historical first-sample session stores just the fixed sample ID.
    terms = start["loan"] if "loan" in start else loan_fields(SAMPLE_LOAN)
    if (start["kind"] != "session_start" or start["lang"] != record["language"]
            or not start["loan_id"] == record["loan_id"] == terms["loan_id"]
            or (loan is not None and loan_fields(loan) != terms)):
        return None
    document = {
        "schema": schema, "mode": mode,
        "seal": record["seal_sha256"], "language": record["language"],
        "decision": record["consent"] or "incomplete",
        "before": record["right_first_answer"], "after": record["right_after_samjho"],
        **{field: terms[name] for field, name in _FIGURES.items()},
    }
    if schema == 2:
        document["review_needed"] = needs_review(record)
    return document


def issue(record: dict, loan: Loan, *, synthetic: bool) -> dict | None:
    configure_issuer()
    if _key is None or not verify_record(record):
        return None
    document = _project(record, "synthetic" if synthetic else "live test", 2, loan)
    if document is None or not _valid(document):
        return None
    signature = _key.sign(_message(document))
    return {"document": document, "signature": base64.b64encode(signature).decode("ascii")}


def _decode(text: str) -> bytes:
    raw = base64.b64decode(text, validate=True)
    if base64.b64encode(raw).decode("ascii") != text:
        raise ValueError("Non-canonical base64")
    return raw


def verify(receipt: dict, trusted_key: str, record: dict | None = None) -> bool:
    """Validate the signature and optionally bind a full record to that exact signed seal."""
    try:
        if not isinstance(receipt, dict) or set(receipt) != {"document", "signature"}:
            return False
        doc = receipt["document"]
        if not isinstance(doc, dict) or not _valid(doc):
            return False
        key = Ed25519PublicKey.from_public_bytes(_decode(trusted_key))
        key.verify(_decode(receipt["signature"]), _message(doc))
        return record is None or (
            isinstance(record, dict) and doc["seal"] == record.get("seal_sha256") and verify_record(record)
            and doc == _project(record, doc["mode"], doc["schema"])
        )
    except (InvalidSignature, AttributeError, ValueError, TypeError, LookupError, RecursionError, OverflowError):
        return False
