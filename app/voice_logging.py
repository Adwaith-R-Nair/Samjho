"""Keep raw speech, service headers and call credentials out of runtime diagnostics."""

import logging
from types import TracebackType

from loguru import logger

_PROVIDERS = ("pipecat", "sarvamai", "sarvam", "twilio")
_VOICE_MODULES = _PROVIDERS + ("app.voice", "app.phone", "app.flow", "app.recording", "app.malayalam")


def _voice_trace(trace: TracebackType | None) -> bool:
    while trace is not None:
        module = trace.tb_frame.f_globals.get("__name__", "")
        if isinstance(module, str) and any(module == name or module.startswith(name + ".") for name in _VOICE_MODULES):
            return True
        trace = trace.tb_next
    return False


def _without_voice_exception(record: logging.LogRecord) -> bool:
    # asyncio and Uvicorn can report an uncaught provider exception independently of Loguru.
    if record.exc_info and (record.name in _VOICE_MODULES or _voice_trace(record.exc_info[2])):
        record.msg = "Voice processing failed"
        record.args = ()
        record.exc_info = record.exc_text = record.stack_info = None
    return True


def _server_log(record: logging.LogRecord) -> bool:
    # Uvicorn reuses its error logger for WebSocket frame and handshake diagnostics.
    if record.levelno < logging.INFO:
        return False
    args = record.args
    http = record.name == "uvicorn.access"
    if http or "WebSocket %s" in str(record.msg):
        # Preserve the positional arguments expected by Uvicorn's access formatter.
        path_index = 2 if http else 1
        if not isinstance(args, tuple) or len(args) <= path_index:
            return False
        clean = list(args)
        clean[0] = "client"
        clean[path_index] = str(clean[path_index]).partition("?")[0]
        record.args = tuple(clean)
    return _without_voice_exception(record)


def configure_voice_logging() -> None:
    """Call before Pipecat imports and the first dial. Repeated setup keeps existing log sinks."""
    # Suppress by module at the source, including future sinks. The provider also logs
    # untrusted responses at WARNING and request metadata at INFO.
    for name in _PROVIDERS:
        logger.disable(name)

    # Sarvam's generated SDK uses 'fern'. Twilio and websockets also use stdlib logging.
    # Stop their own loggers and set the inherited level for child modules loaded later.
    for name in (*_PROVIDERS, "fern", "twilio.http_client", "twilio.async_http_client",
                 "websockets.client", "websockets.server", "uvicorn.asgi"):
        channel = logging.getLogger(name)
        channel.disabled = True
        channel.setLevel(logging.CRITICAL + 1)
    for name in ("httpx", "httpcore", "urllib3"):
        channel = logging.getLogger(name)
        if channel.level < logging.WARNING:
            channel.setLevel(logging.WARNING)

    for name in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(name).addFilter(_server_log)
    for name in ("asyncio", "app.flow", "app.voice", "app.phone"):
        logging.getLogger(name).addFilter(_without_voice_exception)
