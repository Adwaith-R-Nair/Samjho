"""Samjho web server: serves the one-screen UI and the API it talks to."""

import asyncio
import hmac
import json
import secrets
import time
from contextlib import aclosing, asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query, Request, Response, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import examples, loans, phone, recording, records
from app.config import load_settings
from app.flow import Session
from app.loan import KFS_REFUSED, LIMIT_REFUSED, LOANS, SAMPLE_LOAN, Loan, kfs_sha256, public
from app.record import verify_record

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
SESSION_TTL = 30 * 60
MAX_SESSIONS = 200

_sessions: dict[str, tuple[float, Session]] = {}


async def _warm_voice() -> None:
    """Load the voice engine in the background as soon as the server starts, when voice is set up.

    Importing Pipecat and its models takes several seconds. Done lazily, it happened inside the first phone call,
    and a friend testing on 29 Nov heard about 7 s of silence after answering and the call dropped. The server
    still answers at once; typing mode never needs this.
    """
    if not load_settings().voice_ready:
        return

    def load() -> None:
        import app.voice  # noqa: F401

    asyncio.get_running_loop().run_in_executor(None, load)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    records.seed()
    await _warm_voice()
    yield


app = FastAPI(title="Samjho", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)


def _prune() -> None:
    now = time.time()
    for sid in [sid for sid, (t, _) in _sessions.items() if now - t > SESSION_TTL]:
        del _sessions[sid]
    while len(_sessions) > MAX_SESSIONS:
        del _sessions[min(_sessions, key=lambda sid: _sessions[sid][0])]


class StartIn(BaseModel):
    lang: str = "hi"
    loan: str = ""


class SayIn(BaseModel):
    session_id: str
    text: str


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


def _viewer(request: Request, response: Response) -> str:
    response.headers["Cache-Control"] = "no-store"
    viewer = request.cookies.get("samjho_viewer")
    if not viewer:
        viewer = secrets.token_urlsafe(32)
        response.set_cookie("samjho_viewer", viewer, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https")
    return viewer


@app.get("/api/status")
def status(request: Request, response: Response) -> dict:
    _viewer(request, response)
    settings = load_settings()
    result = settings.status()
    demo = phone.demo_number() if settings.judge_token and settings.phone_ready else ""
    result["demo_phone"] = {"ready": bool(demo), "to": phone.mask(demo) if demo else ""}
    result["access_required"] = bool(settings.judge_token)
    has_replay = recording.has_replays()  # replays/*/manifest.json (SAMJHO_REPLAY_DIR overrides the folder)
    result["replay"] = {"ready": has_replay, "reason": "" if has_replay else "No public replay: our testers' calls stay private"}
    return result


_starts: dict[str, list[float]] = {}
STARTS_PER_MINUTE = 30  # per address; a script starting hundreds pushed out other people's live sessions


def _loan_or_404(key: str) -> Loan:
    if not key:
        return SAMPLE_LOAN
    loan = loans.get(key)
    if loan is None:
        raise HTTPException(404, "Loan unavailable. Select a sample or check the statement again.")
    return loan


@app.get("/api/loans")
def available_loans() -> list[dict]:
    return [public(loan) for loan in LOANS.values()]


@app.post("/api/kfs/check")
async def check_kfs(request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16_384:
            raise HTTPException(413, "Statement too large.")
        body.extend(chunk)
    try:
        fields = json.loads(body)
    except (ValueError, RecursionError):
        fields = {}
    if not isinstance(fields, dict):
        fields = {}
    key = load_settings().judge_token
    provided = fields.get("k")
    if key and (not isinstance(provided, str) or not hmac.compare_digest(
            key.encode(), provided.encode(errors="surrogatepass"))):
        raise HTTPException(403, "Enter the demo access code to check a statement.")
    loan, reasons = loans.from_fields(fields)
    if loan is None:
        headline = KFS_REFUSED if any(r["kind"] == "kfs" for r in reasons) else LIMIT_REFUSED
        return {"ok": False, "headline": headline, "reasons": reasons}
    return {"ok": True, "loan": loans.put(loan), "facts": public(loan), "kfs_sha256": kfs_sha256(loan)}


@app.post("/api/text/start")
def text_start(body: StartIn, request: Request, response: Response) -> dict:
    loan = _loan_or_404(body.loan)
    _prune()
    now, ip = time.time(), phone.client_ip(request)
    recent = [t for t in _starts.get(ip, []) if now - t < 60]
    if len(recent) >= STARTS_PER_MINUTE or len(_sessions) >= MAX_SESSIONS:
        raise HTTPException(429, "Too many sessions right now. Please try again in a minute.")
    _starts[ip] = recent + [now]
    for stale in [k for k, ts in _starts.items() if all(now - t >= 60 for t in ts)]:
        del _starts[stale]
    session = Session(loan, lang=body.lang)
    session.meta["viewer"] = _viewer(request, response)
    _sessions[session.id] = (time.time(), session)
    return {"session_id": session.id, "events": session.start(), "loan": public(loan)}


@app.post("/api/text/say")
def text_say(body: SayIn) -> dict:
    found = _sessions.get(body.session_id)
    if not found:
        raise HTTPException(404, "session expired, start again")
    session = found[1]
    _sessions[body.session_id] = (time.time(), session)
    with session.turn_lock:
        return {"events": session.hear(body.text[:500]), "done": session.done}


class TextEndIn(BaseModel):
    session_id: str


@app.post("/api/text/end")
def text_end(body: TextEndIn) -> dict:
    found = _sessions.get(body.session_id)
    if not found:
        raise HTTPException(404, "Session expired. Start again.")
    session = found[1]
    with session.turn_lock:
        return {"events": session.abandon("ended from the page"), "done": session.done}


@app.post("/api/verify")
async def verify_upload(request: Request) -> dict:
    """Read a bounded, disposable copy. Malformed records fail verification."""
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 500_000:
            raise HTTPException(413, "Record exceeds 500,000 bytes.")
        body.extend(chunk)
    try:
        record = json.loads(body)
        valid = (isinstance(record, dict) and isinstance(record.get("entries"), list)
                 and all(isinstance(e, dict) for e in record["entries"]) and verify_record(record))
    except (TypeError, ValueError, RecursionError, OverflowError):
        valid = False
    return {"valid": valid}


@app.get("/api/example/{name}")
def example(name: str, lang: str = "hi") -> dict:
    scenario = examples.scenarios().get(name)
    if not scenario:
        raise HTTPException(404, "Unknown example.")
    return {"label": "SYNTHETIC", "turns": examples.run(scenario, lang)}


@app.get("/stage")
def stage() -> FileResponse:
    return FileResponse(WEB_DIR / "stage.html")


@app.get("/lender")
def lender() -> FileResponse:
    return FileResponse(WEB_DIR / "lender.html")


def _review_scope(request: Request, response: Response) -> str | None:
    response.headers["Cache-Control"] = "no-store"
    key = load_settings().judge_token
    if not key:
        return request.cookies.get("samjho_viewer", "")
    if not hmac.compare_digest(request.headers.get("X-Samjho-Key", "").encode(), key.encode()):
        raise HTTPException(403, "This page needs its access code.")
    return None


@app.get("/api/records")
def review_queue(request: Request, response: Response, case: str = "", limit: int = Query(100, ge=1, le=500)) -> dict:
    return records.overview(_review_scope(request, response), case, limit)


@app.post("/api/records/{session_id}/verify")
def review_verify(session_id: str, request: Request, response: Response) -> dict:
    result = records.verify(session_id, _review_scope(request, response))
    if result is None:
        raise HTTPException(404, "This session is unavailable.")
    return result


@app.websocket("/ws/browser")
async def ws_browser(websocket: WebSocket, lang: str = "hi", record: int = 0) -> None:
    """Browser voice: PCM16 16 kHz audio both ways, UI events as JSON. See app/voice.py."""
    # A page on another site must not open voice sessions here: WebSockets skip CORS, and four idle tabs from
    # anywhere would lock everyone out of browser voice (code review, 30 Nov).
    origin, host = websocket.headers.get("origin", ""), websocket.headers.get("host", "")
    if origin and host and urlparse(origin).netloc != host:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    settings = load_settings()
    key = settings.sarvam_api_key
    if not key:
        await websocket.send_json({"type": "case", "case": "KEY_NOT_SET", "detail": "SARVAM_API_KEY not set"})
        await websocket.close()
        return
    from app.voice import run_browser_session  # imported here so text mode starts without loading Pipecat

    await run_browser_session(websocket, lang, key, record=record == 1 and settings.recording_enabled,
                              viewer=websocket.cookies.get("samjho_viewer", ""))


class CallIn(BaseModel):
    phone: str
    loan: str = ""
    consent: bool = False
    lang: str = "hi"
    k: str = ""
    record: bool = False


@app.post("/api/call")
async def api_call(body: CallIn, request: Request, response: Response) -> dict:
    """Places one demo call (see app/phone.py for the checks). Returns a watch id for /ws/watch."""
    try:
        return await phone.desk().place(
            body.phone.strip().replace(" ", ""),
            body.consent,
            body.lang,
            body.k,
            phone.client_ip(request),
            body.record and load_settings().recording_enabled,
            viewer=_viewer(request, response),
            loan=_loan_or_404(body.loan),
        )
    except phone.CallRefused as e:
        raise HTTPException(e.status, e.message) from None


class EndIn(BaseModel):
    watch_id: str


@app.post("/api/call/end")
async def api_call_end(body: EndIn) -> dict:
    """Hangs up a call placed from this page; the watch id returned by /api/call is the permission."""
    if not await phone.desk().hang_up(body.watch_id):
        raise HTTPException(404, "No such call, or it has already ended.")
    return {"ok": True}


@app.websocket("/ws/twilio")
async def ws_twilio(websocket: WebSocket) -> None:
    """Twilio Media Stream for a call placed by /api/call; rejected without its one-time token."""
    if not load_settings().phone_ready:  # calls off: never accept a stream (and never load Pipecat for one)
        await websocket.close(code=1008)
        return
    await websocket.accept()
    await phone.desk().run_stream(websocket)


@app.websocket("/ws/watch")
async def ws_watch(websocket: WebSocket, id: str = "") -> None:
    """Follows a phone call live: sends the call's UI events as JSON, then closes when the call ends."""
    await websocket.accept()
    hub = phone.desk().hub
    if not hub.exists(id):
        await websocket.send_json({"type": "case", "case": "WATCH_UNKNOWN", "detail": "No such call, or it expired"})
        await websocket.close()
        return
    try:
        async with aclosing(hub.subscribe(id)) as events:
            async for ev in events:
                await websocket.send_json(ev)
        await websocket.close()
    except Exception:  # the watcher left; the call goes on
        pass


@app.get("/api/replays")
def replays() -> list[dict]:
    """Recorded consented sessions, newest first (their manifests)."""
    return recording.list_replays()


@app.get("/api/replays/{rid}/events")
def replay_events(rid: str) -> list[dict]:
    events = recording.read_events(rid)
    if events is None:
        raise HTTPException(404, "no such replay")
    return events


@app.get("/api/replays/{rid}/audio")
def replay_audio(rid: str) -> FileResponse:
    path = recording.replay_file(rid, "audio.wav")
    if path is None:
        raise HTTPException(404, "no audio for this replay")
    return FileResponse(path, media_type="audio/wav")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
