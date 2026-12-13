"""Browser identity and transport protections for the single-process demo."""

import hmac
import json
import os
import re
import secrets
from ipaddress import ip_address
from pathlib import Path

from fastapi import HTTPException, Request, Response
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import recording

_COOKIE = "samjho_viewer"
_SIGNING_KEY = secrets.token_bytes(32)  # Like the live queue, browser identities expire on restart.


def _signature(viewer: str) -> str:
    return hmac.digest(_SIGNING_KEY, viewer.encode("ascii"), "sha256").hex()


def viewer_id(connection: HTTPConnection) -> str:
    """Keep the cookie signature out of sessions, the watch hub and the review queue."""
    cookie = connection.cookies.get(_COOKIE, "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}\.[0-9a-f]{64}", cookie):
        return ""
    viewer, signature = cookie.split(".")
    return viewer if hmac.compare_digest(signature, _signature(viewer)) else ""


def _browser_scheme(connection: HTTPConnection) -> str:
    """Railway terminates TLS before the HTTP or WS hop to this worker."""
    domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip().lower()
    if domain and connection.headers.get("host", "").lower() == domain:
        return "https"
    return "https" if connection.scope["scheme"] in ("https", "wss") else "http"


def ensure_viewer(request: Request, response: Response) -> str:
    viewer = viewer_id(request)
    if not viewer:
        viewer = secrets.token_urlsafe(32)
        response.set_cookie(_COOKIE, f"{viewer}.{_signature(viewer)}", httponly=True,
                            samesite="strict", secure=_browser_scheme(request) == "https")
    return viewer


def same_origin(connection: HTTPConnection) -> bool:
    """Browser writes and WebSockets must come from this site. CLI clients omit Origin."""
    origins = connection.headers.getlist("origin")
    if not origins:
        return True
    scheme = _browser_scheme(connection)
    host = connection.headers.get("host", "")
    return bool(host and len(origins) == 1 and origins[0].lower() == f"{scheme}://{host.lower()}")


def direct_local(connection: HTTPConnection) -> bool:
    """Reject proxy traffic even if the last hop or forwarded Host says localhost."""
    if not connection.client or any(
        k in connection.headers for k in ("forwarded", "x-forwarded-for", "x-forwarded-host",
                                          "x-forwarded-proto", "cf-connecting-ip", "x-real-ip")
    ):
        return False
    try:
        return (ip_address(connection.client.host).is_loopback
                and connection.url.hostname in ("localhost", "127.0.0.1", "::1"))
    except ValueError:
        return False


def replay_root(request: Request) -> Path | None:
    """Only a separate, deliberately selected demo directory can ever reach local playback."""
    if not direct_local(request):
        return None
    try:
        root = recording.replay_dir().resolve()
        private = recording.DEFAULT_DIR.resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    if root.is_relative_to(private) or private.is_relative_to(root):
        return None
    return root


def demo_file(root: Path | None, rid: str, name: str) -> Path | None:
    if root is None:
        return None
    try:
        path = recording.replay_file(rid, name, root)
        # Also reject aliases to other sessions and files within the approved folder.
        return path if path == root / rid / name else None
    except (OSError, RuntimeError, ValueError):
        return None


def manifests(root: Path | None) -> list[dict]:
    if root is None:
        return []
    try:
        folders = list(root.iterdir())
    except OSError:
        return []
    rows = []
    for folder in folders:
        path = demo_file(root, folder.name, "manifest.json")
        if path:
            try:
                row = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError):
                continue
            if isinstance(row, dict):
                rows.append({**row, "id": folder.name})
    return sorted(rows, key=lambda row: str(row.get("started_at", "")), reverse=True)


class APIPrivacy:
    """Cap JSON as it arrives, before FastAPI parses it. Include errors and audio in no-store."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        api = scope["path"].startswith("/api/")

        async def protect(message: Message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Content-Security-Policy"] = "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
                if api:
                    headers["Cache-Control"] = "no-store"
                    headers["Cross-Origin-Resource-Policy"] = "same-origin"
            await send(message)

        if api and scope["method"] == "POST" and not same_origin(HTTPConnection(scope)):
            await JSONResponse({"detail": "Use this site's own page."}, 403)(scope, receive, protect)
            return
        # The record verifier and statement checker enforce their own streaming limits.
        bounded = scope["path"].startswith(("/api/call", "/api/text/", "/api/challenge", "/api/guide", "/api/invest"))
        size = 0

        async def limited_receive():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > 16_384:
                raise HTTPException(413, "Request too large.")
            return message

        await self.app(scope, limited_receive if bounded else receive, protect)
