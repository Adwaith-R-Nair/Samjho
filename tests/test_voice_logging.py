"""Exercise actual logging paths using synthetic messages, without loading a speech provider."""

import asyncio
import io
import logging
from types import FunctionType

import pytest
from loguru import logger
from uvicorn.logging import AccessFormatter

from app.voice_logging import configure_voice_logging


def _as_module(function, name):
    """Simulate the module name Loguru reads from the caller frame."""
    return FunctionType(function.__code__, {"__name__": name, "logger": logger})


def _provider_logs():
    logger.trace("synthetic-handshake")
    logger.debug("synthetic-transcript")
    logger.info("synthetic-headers")
    logger.warning("synthetic-message")
    try:
        raise ValueError("synthetic-credential")
    except ValueError:
        logger.exception("synthetic-failure")


def _turn_info():
    logger.info("Samjho browser turn 2: 900 ms end of speech to first bot audio")


def test_provider_messages_never_reach_existing_or_late_debug_sinks():
    previous, later = [], []
    first = logger.add(previous.append, level="TRACE")
    try:
        configure_voice_logging()
        configure_voice_logging()
        second = logger.add(later.append, level="TRACE")
        try:
            for module in ("pipecat.services.sarvam.stt", "pipecat.services.sarvam.tts",
                           "pipecat.runner.utils", "pipecat.pipeline.worker", "sarvamai", "twilio"):
                _as_module(_provider_logs, module)()
            _as_module(_turn_info, "app.voice")()
        finally:
            logger.remove(second)
    finally:
        logger.remove(first)
    for messages in (previous, later):
        assert len(messages) == 1
        assert "900 ms" in messages[0] and "synthetic-" not in messages[0]


@pytest.mark.parametrize("name", [
    "fern", "sarvamai.core.http_client", "twilio.http_client", "twilio.async_http_client",
    "websockets.client", "websockets.server", "uvicorn.asgi",
])
def test_sdk_headers_and_exceptions_do_not_reach_stdlib_handlers(name, monkeypatch):
    configure_voice_logging()
    channel = logging.getLogger(name)
    stream = io.StringIO()
    monkeypatch.setattr(channel, "handlers", [logging.StreamHandler(stream)])
    channel.info("synthetic-headers")
    try:
        raise RuntimeError("synthetic-credential")
    except RuntimeError:
        channel.exception("synthetic-provider-error")
    assert stream.getvalue() == ""


def test_server_logs_keep_method_path_status_without_query_or_peer():
    configure_voice_logging()
    channel = logging.getLogger("uvicorn.access")
    args = ("192.0.2.1:54321", "GET", "/stage?k=synthetic-pass", "1.1", 200)
    entry = channel.makeRecord(channel.name, logging.INFO, "", 1, '%s - "%s %s HTTP/%s" %d', args, None)
    assert channel.filter(entry)
    output = AccessFormatter("%(client_addr)s %(request_line)s %(status_code)s", use_colors=False).format(entry)
    assert "GET /stage HTTP/1.1 200" in output and "synthetic" not in output and "192.0.2" not in output


@pytest.mark.parametrize("suffix", ["[accepted]", "403"])
def test_websocket_logs_hide_watch_ids_frames_and_headers(suffix):
    configure_voice_logging()
    channel = logging.getLogger("uvicorn.error")
    args = ("192.0.2.1:54321", "/ws/watch?id=synthetic-watch")
    request = channel.makeRecord(channel.name, logging.INFO, "", 1, '%s - "WebSocket %s" ' + suffix, args, None)
    assert channel.filter(request)
    assert request.getMessage() == 'client - "WebSocket /ws/watch" ' + suffix
    assert not channel.filter(channel.makeRecord(channel.name, logging.DEBUG, "", 1, "synthetic-frame", (), None))


def _fail():
    raise ValueError("synthetic-credential")


@pytest.mark.parametrize("name", ["asyncio", "uvicorn.error", "app.flow"])
def test_async_voice_exception_does_not_include_cause_or_traceback(name, monkeypatch):
    configure_voice_logging()
    channel = logging.getLogger(name)
    stream = io.StringIO()
    monkeypatch.setattr(channel, "handlers", [logging.StreamHandler(stream)])
    try:
        _as_module(_fail, "pipecat.services.sarvam.stt")()
    except ValueError:
        channel.exception("synthetic-async-exception")
    assert stream.getvalue().strip() == "Voice processing failed"


def test_unrelated_server_diagnostics_are_preserved():
    configure_voice_logging()
    channel = logging.getLogger("uvicorn.error")
    entry = channel.makeRecord(channel.name, logging.INFO, "", 1, "Server started", (), None)
    assert channel.filter(entry) and entry.getMessage() == "Server started"


def test_replay_failure_keeps_only_the_error_type():
    from app.voice import save_recording

    class UnwritableReplay:
        def save(self):
            raise PermissionError("synthetic-private-path")

    messages = []
    sink = logger.add(messages.append, level="TRACE", diagnose=True)
    try:
        asyncio.run(save_recording(UnwritableReplay()))
    finally:
        logger.remove(sink)
    output = "".join(messages)
    assert "PermissionError" in output and "synthetic-private-path" not in output and "Traceback" not in output
