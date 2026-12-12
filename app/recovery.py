"""Opt-in, encrypted local recovery of recent handoff instructions at close.

Only the server writes. A local operator needs the separate key and a full seal.
Neither the full record nor a viewer identifier belongs in this store.
"""
import base64
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_LIMIT = 500
_ROOT = Path(__file__).resolve().parents[1]
# Append only. Enum positions are part of the on-disk v1 format.
_DECISIONS = ("YES", "NO", "LATER", "STOPPED", "NOT SEALED", "NOT STARTED", "INCOMPLETE")
_STEPS = ("file", "close", "wait", "stop", "clarify", "protect")
_CHANNELS = ("typed", "browser", "phone")
_ERRORS = (ValueError, TypeError, OSError, RuntimeError, sqlite3.Error, InvalidTag)


def _settings(directory: str, key: str) -> tuple[Path, AESGCM]:
    raw = base64.b64decode(key, validate=True)
    if len(raw) != 32 or base64.b64encode(raw).decode("ascii") != key:
        raise ValueError
    root = Path(directory)
    if not root.is_absolute():
        raise ValueError
    root = root.resolve(strict=True)
    db = root / "handoffs.sqlite3"
    if root.is_relative_to(_ROOT) or not root.is_dir() or db.resolve() != db:
        raise ValueError
    return db, AESGCM(raw)


def _aad(pos: int) -> bytes:
    return b"Samjho handoff v1\n" + str(pos).encode("ascii")


def _read(db: sqlite3.Connection, crypto: AESGCM) -> dict[bytes, bytes]:
    # Authenticate the whole small window before returning even one recommendation.
    rows = {}
    result = db.execute("SELECT pos,payload FROM handoffs ORDER BY pos LIMIT ?", (_LIMIT + 1,))
    for pos, payload in result:
        if len(rows) >= _LIMIT or not isinstance(payload, bytes) or len(payload) != 63:
            raise ValueError
        packet = crypto.decrypt(payload[:12], payload[12:], _aad(pos))
        if packet[:32] in rows:
            raise ValueError
        rows[packet[:32]] = packet[32:]
    return rows


def save(seal: str, decision: str, step: str, channel: str) -> str:
    """Called only with a verified live test record, never an uploaded file."""
    directory = os.getenv("SAMJHO_REVIEW_DIR", "")
    key = os.getenv("SAMJHO_REVIEW_KEY", "")
    if not directory and not key:
        return "off"
    try:
        path, crypto = _settings(directory, key)
        if not re.fullmatch("[0-9a-f]{64}", seal):
            return "unavailable"
        digest = bytes.fromhex(seal)
        values = bytes((_DECISIONS.index(decision), _STEPS.index(step), _CHANNELS.index(channel)))
        with closing(sqlite3.connect(path, timeout=0.15)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS handoffs (pos INTEGER PRIMARY KEY, payload BLOB NOT NULL)")
            rows = _read(db, crypto)
            if digest in rows:
                return "saved" if rows[digest] == values else "unavailable"
            pos = db.execute("SELECT coalesce(max(pos),0)+1 FROM handoffs").fetchone()[0]
            nonce = os.urandom(12)
            payload = nonce + crypto.encrypt(nonce, digest + values, _aad(pos))
            db.execute("INSERT INTO handoffs(pos,payload) VALUES (?,?)", (pos, payload))
            db.execute("DELETE FROM handoffs WHERE pos <= ?", (pos - _LIMIT,))
        return "saved"
    except _ERRORS:
        return "unavailable"


def lookup(seal: str) -> dict[str, str] | None:
    """Read only. All failure paths, absent seals and expired rows are inconclusive."""
    try:
        if not re.fullmatch("[0-9a-f]{64}", seal):
            return None
        path, crypto = _settings(os.getenv("SAMJHO_REVIEW_DIR", ""), os.getenv("SAMJHO_REVIEW_KEY", ""))
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.15)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            choice, step, channel = _read(db, crypto)[bytes.fromhex(seal)]
        return {"decision": _DECISIONS[choice], "step": _STEPS[step], "channel": _CHANNELS[channel]}
    except (*_ERRORS, LookupError):
        return None
