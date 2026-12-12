"""Run the optional browser checks against a temporary loopback instance without provider keys."""
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    # Do not inherit credentials, private replay paths or a configured receipt issuer.
    for name in (
        "SARVAM_API_KEY", "GOOGLE_API_KEY", "JUDGE_TOKEN", "PUBLIC_BASE_URL",
        "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER",
        "MY_PHONE_NUMBER", "SUPERVISOR_PHONE_NUMBER", "SAMJHO_SIGNING_KEY", "SAMJHO_REPLAY_DIR",
        "SAMJHO_REVIEW_KEY", "SAMJHO_REVIEW_DIR",
    ):
        os.environ[name] = ""
    os.environ.update(PYTHON_DOTENV_DISABLED="1", RECORDING_ENABLED="false", CALLS_ENABLED="false")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config("app.main:app", access_log=False, log_level="warning"))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 25
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Local server failed to start")
                time.sleep(0.05)
            return subprocess.run(
                ["node", "scripts/browser_smoke.cjs", port],
                cwd=ROOT, env={**os.environ, "NODE_PATH": str(ROOT / "scratch/browser/node_modules")},
                timeout=240, check=False,  # Propagate the browser process exit code.
            ).returncode
        finally:
            server.should_exit = True
            worker.join(timeout=10)


if __name__ == "__main__":
    sys.exit(main())
