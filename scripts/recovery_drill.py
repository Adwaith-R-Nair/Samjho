"""Exercise a synthetic typed session and abruptly exit after close in a disposable directory."""
import base64
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _writer() -> None:
    from app.challenge import _OPENING
    from app.sessions import make_session

    # Isolated process using the real typed close path, with invented inputs.
    session = make_session(lang="en", recording=False)
    session.start()
    for text in (*_OPENING["en"], "They asked for extra money", "No"):
        session.hear(text)
    if not session.done or session.consent != "declined":
        raise RuntimeError
    print(session.record()["seal_sha256"], flush=True)
    os._exit(23)  # Bypass interpreter cleanup only after the record has been sealed.


def main() -> int:
    print("Synthetic drill | Fictional terms, private report, refusal. No phone call.")
    try:
        with tempfile.TemporaryDirectory() as directory:
            keep = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR")
            env = {k: os.environ[k] for k in keep if k in os.environ}
            env.update(PYTHON_DOTENV_DISABLED="1", SAMJHO_REVIEW_DIR=directory,
                       SAMJHO_REVIEW_KEY=base64.b64encode(os.urandom(32)).decode("ascii"))

            def run(*args):
                return subprocess.run([sys.executable, "-B", *args], cwd=ROOT, env=env,
                                      check=False, capture_output=True, text=True, timeout=12)

            writer = run("-c", "from scripts.recovery_drill import _writer; _writer()")
            seal = writer.stdout.strip()
            if writer.returncode == 23 and re.fullmatch("[0-9a-f]{64}", seal):
                print("Process exited after close. Checking the full seal in a fresh process.")
                reader = run("scripts/recover_handoff.py", seal)
                if reader.returncode == 0 and "NO | protect" in reader.stdout:
                    print(reader.stdout.strip())
                    return 0
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    print("UNAVAILABLE | Stop and reconcile independently.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
