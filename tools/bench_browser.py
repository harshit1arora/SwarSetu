"""Run the mobile browser fixture against a fresh database and tear down just that server."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as folder:
    db = Path(folder) / "browser-fixture.sqlite3"
    env = os.environ.copy()
    for name in (
        "DATABASE_URL",
        "VERCEL",
        "PUBLIC_ORIGIN",
        "ANTHROPIC_API_KEY",
        "GROQ_API_KEY",
        "AZURE_SPEECH_KEY",
        "TWILIO_AUTH_TOKEN",
    ):
        env.pop(name, None)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    args = [sys.executable, "judge_demo.py", "--db", str(db), "--mode", "fixture"]
    subprocess.run([*args, "import-data"], cwd=root, env=env, check=True)
    with (Path(folder) / "server.log").open("w") as log:
        proc = subprocess.Popen(
            [*args, "serve", "--port", str(port)],
            cwd=root,
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(80):
                try:
                    with urlopen(base + "/account", timeout=1):
                        break
                except OSError:
                    if proc.poll() is not None:
                        raise RuntimeError("Judge server exited")
                    time.sleep(0.25)
            else:
                raise RuntimeError("Timed out waiting for judge server")
            subprocess.run(
                ["node", "tests/judge-browser.cjs"],
                cwd=root,
                env=dict(env, JUDGE_DB=str(db), JUDGE_ORIGIN=base),
                check=True,
                timeout=150,
            )
        finally:
            proc.terminate()
            proc.wait(timeout=10)
