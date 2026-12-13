"""Samjho pages, local assets, conversation channels and APIs."""

import asyncio
import hmac
import json
import os
import re
import threading
import time
from contextlib import aclosing, asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.config import load_settings

# isort: split
# Load local settings before importing anything that could initialise the issuer.
from app import examples, loans, phone, privacy, receipts, recording, records
from app.flow import Session
from app.guide import CLIPS, TOPICS, Guide, clip_name, figures
from app.invest import InvestRequest, SipPractice
from app.loan import (
    KFS_REFUSED,
    LIMIT_REFUSED,
    LOANS,
    SAMPLE_LOAN,
    Loan,
    kfs_sha256,
    public,
)
from app.record import verify_record
from app.sessions import make_session
from app.voice_logging import configure_voice_logging

configure_voice_logging()
receipts.configure_issuer()

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
SESSION_TTL = 30 * 60
MAX_SESSIONS = 200

_sessions: dict[str, tuple[float, Session]] = {}
_sessions_lock = threading.Lock()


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
app.add_middleware(privacy.APIPrivacy)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default response includes the rejected input, sometimes an entire request.
    detail = "Check your input and try again."
    if request.url.path == "/api/text/say" and any(e["type"] == "string_too_long" and
            e["loc"][-1:] == ("text",) for e in exc.errors()):
        detail = "Reply in 500 characters or fewer. Your reply was not recorded."
    return JSONResponse({"detail": detail}, status_code=422)


def _prune(now: float) -> None:
    """Caller holds the registry lock. Never evict a turn while it is being processed."""
    for sid, (last, session) in list(_sessions.items()):
        if now - last >= SESSION_TTL and not session.turn_lock.locked():
            del _sessions[sid]
    for ip in [k for k, ts in _starts.items() if now - ts[-1] >= 60]:
        del _starts[ip]


class StartIn(BaseModel):
    lang: str = Field("hi", max_length=16)
    loan: str = Field("", max_length=128)


class SayIn(BaseModel):
    session_id: str = Field(max_length=64)
    text: str = Field(max_length=500)


@app.get("/healthz")
def healthz(response: Response) -> dict:
    revision = os.getenv("RAILWAY_GIT_COMMIT_SHA", "")
    if re.fullmatch(r"[a-fA-F0-9]{40}", revision):
        response.headers["X-Samjho-Revision"] = revision[:12]
    return {"ok": True}


@app.get("/api/status")
def status(request: Request, response: Response) -> dict:
    privacy.ensure_viewer(request, response)
    settings = load_settings()
    result = settings.status()
    demo = phone.demo_number() if settings.judge_token and settings.phone_ready else ""
    result["demo_phone"] = {"ready": bool(demo), "to": phone.mask(demo) if demo else ""}
    result["access_required"] = bool(settings.judge_token)
    has_replay = bool(privacy.manifests(privacy.replay_root(request)))
    result["replay"] = {"ready": has_replay, "reason": "" if has_replay else "No public replay: our testers' calls stay private"}
    return result


_starts: dict[str, list[float]] = {}
STARTS_PER_MINUTE = 30  # per address; a script starting hundreds pushed out other people's live sessions


def _loan_or_404(key: str, lang: str) -> Loan:
    if not key:
        return SAMPLE_LOAN
    loan = loans.get(key)
    if loan is None:
        raise HTTPException(404, "Loan unavailable. Select a sample or check the statement again.")
    if lang == "ml" and key not in LOANS:
        raise HTTPException(422, "Malayalam currently supports the two sample loans only.")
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
    loan = _loan_or_404(body.loan, body.lang)
    ip = phone.client_ip(request)
    with _sessions_lock:
        now = time.monotonic()
        _prune(now)
        recent = [t for t in _starts.get(ip, []) if now - t < 60]
        if len(recent) >= STARTS_PER_MINUTE or len(_sessions) >= MAX_SESSIONS:
            raise HTTPException(429, "Too many sessions right now. Please try again in a minute.")
        session = make_session(loan, lang=body.lang)
        session.meta["viewer"] = privacy.ensure_viewer(request, response)
        events = session.start()
        _starts[ip] = recent + [now]
        _sessions[session.id] = (now, session)
    return {"session_id": session.id, "events": events, "loan": public(loan)}


def _text_turn(request: Request, sid: str, text: str | None) -> dict:
    viewer = privacy.viewer_id(request)
    with _sessions_lock:
        found = _sessions.get(sid)
        if not found or not viewer or found[1].meta["viewer"] != viewer:
            raise HTTPException(404, "Session expired. Start again.")
        session = found[1]
    # A slow question only blocks its own session. Recheck after waiting for any earlier turn.
    with session.turn_lock:
        with _sessions_lock:
            now = time.monotonic()
            current = _sessions.get(sid)
            if not current or current[1] is not session:
                raise HTTPException(404, "Session expired. Start again.")
            if now - current[0] >= SESSION_TTL:
                del _sessions[sid]
                raise HTTPException(404, "Session expired. Start again.")
            if not session.done:
                _sessions[sid] = (now, session)
        events = session.abandon("ended from the page") if text is None else session.hear(text)
        return {"events": events, "done": session.done}


@app.post("/api/text/say")
def text_say(body: SayIn, request: Request) -> dict:
    return _text_turn(request, body.session_id, body.text)


class TextEndIn(BaseModel):
    session_id: str = Field(max_length=64)


@app.post("/api/text/end")
def text_end(body: TextEndIn, request: Request) -> dict:
    return _text_turn(request, body.session_id, None)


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
    if name == "malayalam" and lang == "ml":
        return {"label": "SYNTHETIC", "turns": examples.malayalam()}
    if lang == "ml":
        raise HTTPException(422, "Choose the Malayalam walkthrough.")
    scenario = examples.scenarios().get(name)
    if not scenario:
        raise HTTPException(404, "Unknown example.")
    return {"label": "SYNTHETIC", "turns": examples.run(scenario, lang)}


@app.get("/guide")
def guide_page() -> FileResponse:
    return FileResponse(WEB_DIR / "guide.html")


@app.get("/invest")
def invest_page() -> FileResponse:
    return FileResponse(WEB_DIR / "invest.html")


@app.post("/api/invest")
def invest_session(body: InvestRequest) -> dict:
    session = SipPractice(body.lang, body.plan())
    return {"events": session.hear(body.question) if body.question.strip() else session.start()}


@app.get("/api/guide")
def guide_loans() -> dict:
    return {"examples": [figures(loan) for loan in LOANS.values()]}


class GuideIn(BaseModel):
    lang: Literal["hi", "en", "ml"]
    loan: str = Field(max_length=64)
    question: str = Field(min_length=1, max_length=300)
    month_stage: Literal["first", "second"] | None = None


@app.post("/api/guide")
def guide_answer(body: GuideIn) -> dict:
    if body.loan not in LOANS or not body.question.strip():
        raise HTTPException(422, "Choose a sample and ask about its terms.")
    session = Guide(LOANS[body.loan], body.lang, body.month_stage)
    events = session.hear(body.question)
    name = clip_name(body.lang, events[-1]["text"])
    available = session.last in (*TOPICS, "month") and (CLIPS / name).is_file()
    return {"events": events, "audio": "/static/spoken/" + name if available else None}


@app.get("/api/receipt-key")
def receipt_key() -> dict:
    return {"key": receipts.public_key(), "mode": receipts.key_mode}


@app.get("/proof")
def proof() -> FileResponse:
    return FileResponse(WEB_DIR / "proof.html")


@app.get("/lab")
def lab() -> FileResponse:
    return FileResponse(WEB_DIR / "lab.html")


class ChallengeIn(BaseModel):
    lang: Literal["hi", "en", "ml"]
    replies: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(min_length=1, max_length=2)


@app.post("/api/challenge")
def try_replies(body: ChallengeIn) -> dict:
    from app import challenge
    try:
        return challenge.run(body.lang, body.replies)
    except ValueError:
        raise HTTPException(422, "Use a short sample reply.") from None


class StoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lang: Literal["hi", "en", "ml"]
    ending: Literal["agree", "decline", "pressure", "later"]


@app.post("/api/challenge/story")
def story_ending(body: StoryIn) -> dict:
    from app import challenge
    return challenge.story(body.lang, body.ending)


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
        return privacy.viewer_id(request)
    if not hmac.compare_digest(request.headers.get("X-Samjho-Key", "").encode(), key.encode()):
        raise HTTPException(403, "This page needs its access code.")
    return None


@app.get("/api/records")
def review_queue(request: Request, response: Response, case: str = "", limit: int = Query(100, ge=1, le=500)) -> dict:
    return records.overview(_review_scope(request, response), case, limit)


@app.get("/api/wording")
def sample_explanations() -> dict:
    """Fictional sample A only. No dependency on the caller, selected record or counts."""
    from app.wording import bank
    return bank()


@app.get("/api/insights")
def insight_totals(request: Request, response: Response) -> dict:
    from app import insights
    return insights.overview(_review_scope(request, response))


@app.post("/api/records/{session_id}/verify")
def review_verify(session_id: str, request: Request, response: Response) -> dict:
    result = records.verify(session_id, _review_scope(request, response))
    if result is None:
        raise HTTPException(404, "This session is unavailable.")
    return result


class HandoffIn(BaseModel, extra="forbid"):
    seal: str = Field(pattern="^[a-f0-9]{16}$")
    step: Literal["file", "close", "wait", "stop", "clarify", "protect", "redial", "approve"]


@app.post("/api/records/{session_id}/handoff")
def handoff(session_id: str, body: HandoffIn, request: Request, response: Response) -> dict:
    result = records.rehearse(session_id, _review_scope(request, response), body.seal, body.step)
    if result is None:
        raise HTTPException(404, "This session is unavailable.")
    if not result["valid"]:
        raise HTTPException(409, "Record check failed. Stop the handoff.")
    return result


@app.websocket("/ws/browser")
async def ws_browser(websocket: WebSocket, lang: str = "hi", record: int = 0, loan: str = "",
                     guide: int = 0, lab: int = 0, invest: int = 0) -> None:
    """Browser voice: PCM16 16 kHz audio both ways, UI events as JSON. See app/voice.py."""
    # A page on another site must not open voice sessions here: WebSockets skip CORS, and four idle tabs from
    # anywhere would lock everyone out of browser voice (code review, 30 Nov).
    if (not privacy.same_origin(websocket) or (loan and loan not in LOANS)
            or invest not in (0, 1) or (invest and (loan or guide or lab or record or lang not in ("en", "hi", "ml")))
            or guide not in (0, 1) or lab not in (0, 1) or (lab and (guide or loan))
            or ((guide or lab) and (record or lang not in ("hi", "en", "ml")))):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    settings = load_settings()
    key = settings.sarvam_api_key
    if not key:
        await websocket.send_json({"type": "case", "case": "KEY_NOT_SET", "detail": "SARVAM_API_KEY not set"})
        await websocket.close()
        return
    viewer = privacy.viewer_id(websocket)
    if not viewer and not privacy.direct_local(websocket):
        await websocket.close(code=1008)
        return
    from app.voice import (
        run_browser_session,  # imported here so text mode starts without loading Pipecat
    )

    if invest:
        await run_browser_session(websocket, lang, key, viewer=viewer, invest=True)
        return
    await run_browser_session(websocket, lang, key, record=record == 1 and settings.recording_enabled,
                              viewer=viewer, loan=LOANS.get(loan, SAMPLE_LOAN), guide=guide == 1, lab=lab == 1)


class CallIn(BaseModel):
    phone: str = Field(max_length=40)
    loan: str = Field("", max_length=128)
    consent: StrictBool = False
    lang: str = Field("hi", max_length=16)
    k: str = Field("", max_length=256)
    record: StrictBool = False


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
            viewer=privacy.ensure_viewer(request, response),
            replay_root=privacy.replay_root(request),
            loan=_loan_or_404(body.loan, body.lang),
        )
    except phone.CallRefused as e:
        raise HTTPException(e.status, e.message) from None


class EndIn(BaseModel):
    watch_id: str = Field(max_length=64)


@app.post("/api/call/end")
async def api_call_end(body: EndIn, request: Request) -> dict:
    """The watch id and the original browser are both required."""
    viewer = privacy.viewer_id(request)
    if not viewer or not await phone.desk().hang_up(body.watch_id, viewer):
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
    if not privacy.same_origin(websocket):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    hub = phone.desk().hub
    if not hub.exists(id, privacy.viewer_id(websocket)):
        await websocket.send_json({"type": "case", "case": "WATCH_UNKNOWN", "detail": "No such call, or it expired"})
        await websocket.close()
        return
    try:
        async with aclosing(hub.subscribe(id)) as events:
            async for ev in events:
                await websocket.send_json(ev)
        await websocket.close()
    except (WebSocketDisconnect, RuntimeError, OSError):
        return  # The watcher left, the call continues.


@app.get("/api/replays")
def replays(request: Request) -> list[dict]:
    """Only local demo manifests, newest first."""
    return privacy.manifests(privacy.replay_root(request))


@app.get("/api/replays/{rid}/events")
def replay_events(rid: str, request: Request) -> list[dict]:
    root = privacy.replay_root(request)
    if not privacy.demo_file(root, rid, "manifest.json") or not privacy.demo_file(root, rid, "events.jsonl"):
        raise HTTPException(404, "no such replay")
    try:
        events = recording.read_events(rid, root)
    except (OSError, ValueError, RecursionError):
        events = None
    if events is None:
        raise HTTPException(404, "no such replay")
    return events


@app.get("/api/replays/{rid}/audio")
def replay_audio(rid: str, request: Request) -> FileResponse:
    root = privacy.replay_root(request)
    path = privacy.demo_file(root, rid, "audio.wav")
    if path is None or not privacy.demo_file(root, rid, "manifest.json"):
        raise HTTPException(404, "no audio for this replay")
    return FileResponse(path, media_type="audio/wav")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "story.html")


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(WEB_DIR / "print" / "samjho.ico", media_type="image/x-icon")


@app.get("/classic")
def classic() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


class PublicAssets(StaticFiles):
    """Restrict playback even if a recording is accidentally copied into the web directory."""

    async def get_response(self, path, scope):
        file = Path(path)
        public_page = file.suffix in {".js", ".css", ".html"}
        synthetic = file.as_posix() == "audio/her-teachback.m4a" or (
            file.parent == Path("spoken") and file.match("sample-*.mp3"))
        artwork = file.as_posix() in {
            "print/call.webp", "print/cash.webp", "print/rain.webp", "print/samjho.svg",
            "print/fraunces.woff2", "print/fraunces-italic.woff2", "print/dm-sans.woff2",
        }
        if not public_page and not synthetic and not artwork:
            raise HTTPException(404, "Unknown asset.")
        return await super().get_response(path, scope)


app.mount("/static", PublicAssets(directory=WEB_DIR), name="static")
