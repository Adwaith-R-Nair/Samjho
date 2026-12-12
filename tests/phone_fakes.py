"""Shared synthetic phone fixtures and request helpers. No network calls."""

from types import SimpleNamespace

import pytest

GOOD = "+919876543210"
OWNER = "+919000000001"
SID = "CA" + "0" * 28 + "4321"


class FakeTwilio:
    def __init__(self, fail: Exception | None = None) -> None:
        self.made: list[dict] = []
        self.fail = fail
        self.calls = self

        self.ended: list[str] = []

    def __call__(self, *args):
        if len(args) == 1:  # client.calls(sid): a handle to one call
            sid = args[0]
            return SimpleNamespace(update=lambda status: self.ended.append(f"{sid}:{status}"))
        account_sid, auth_token = args  # used as the client factory
        assert account_sid == "AC_test" and auth_token == "tok_test"
        return self

    def create(self, **kw):
        if self.fail:
            raise self.fail
        self.made.append(kw)
        return SimpleNamespace(sid=SID)


@pytest.fixture
def env(monkeypatch):
    values = {
        "SARVAM_API_KEY": "sk_test",
        "TWILIO_ACCOUNT_SID": "AC_test",
        "TWILIO_AUTH_TOKEN": "tok_test",
        "TWILIO_FROM_NUMBER": "+15550001111",
        "PUBLIC_BASE_URL": "https://demo.example.com",
        "CALLS_ENABLED": "true",
    }
    for k, v in values.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("JUDGE_TOKEN", raising=False)
    return monkeypatch


@pytest.fixture
def fake(monkeypatch):
    from app import phone
    from app.limits import CallLimiter

    twilio = FakeTwilio()
    desk = phone.CallDesk(CallLimiter(owner_numbers=[OWNER]), phone.WatchHub(), client_factory=twilio)
    monkeypatch.setattr(phone, "_desk", desk)
    return SimpleNamespace(twilio=twilio, desk=desk)


def call(client, **body):
    payload = {"phone": GOOD, "consent": True, "lang": "hi", "k": ""} | body
    return client.post("/api/call", json=payload)
