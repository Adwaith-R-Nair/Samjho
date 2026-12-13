import os

import pytest

# App imports run during collection, before any fixture can isolate the process signing key.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ.pop("SAMJHO_SIGNING_KEY", None)
os.environ.pop("SAMJHO_REVIEW_KEY", None)
os.environ.pop("SAMJHO_REVIEW_DIR", None)

pytest_plugins = ("tests.phone_fakes",)

# Every setting a developer's .env can hold. Tests start from none of them, as CI does (it has no .env), and a test
# that needs one sets it with monkeypatch. On 30 Nov a test passed on the laptop only because its .env turned calls on.
_LOCAL_SETTINGS = (
    "RAILWAY_PUBLIC_DOMAIN",
    "RAILWAY_GIT_COMMIT_SHA",
    "SARVAM_API_KEY",
    "GOOGLE_API_KEY",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
    "TWILIO_FROM_NUMBER",
    "PUBLIC_BASE_URL",
    "CALLS_ENABLED",
    "RECORDING_ENABLED",
    "JUDGE_TOKEN",
    "MY_PHONE_NUMBER",
    "SUPERVISOR_PHONE_NUMBER",
    "SAMJHO_REPLAY_DIR",
    "SAMJHO_SIGNING_KEY",
    "SAMJHO_REVIEW_DIR",
    "SAMJHO_REVIEW_KEY",
    "LIMIT_NUMBER_COOLDOWN_SECS",
    "LIMIT_NUMBER_PER_DAY",
    "LIMIT_IP_PER_HOUR",
    "LIMIT_GLOBAL_PER_DAY",
)


@pytest.fixture(autouse=True)
def like_ci(monkeypatch):
    """No keys from a developer's .env, and so never a real call to Gemini, Sarvam or Twilio."""
    from app import records

    records.clear()
    for name in _LOCAL_SETTINGS:
        monkeypatch.delenv(name, raising=False)
