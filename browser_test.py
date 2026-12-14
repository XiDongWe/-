"""Run after building frontend. The test database is isolated from personal data."""

import os
import subprocess
import threading
import uvicorn
import tempfile
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent


def run(folder):
    os.environ.update(STUDY_DB=str(Path(folder) / "smoke.db"), AI_API_KEY="")
    from backend.db import engine

    server = uvicorn.Server(
        uvicorn.Config(
            "backend.main:app", host="127.0.0.1", port=18031, log_level="warning"
        )
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        for _ in range(100):
            if not thread.is_alive():
                raise RuntimeError("Test server failed to start")
            try:
                urllib.request.urlopen(
                    "http://127.0.0.1:18031/api/home", timeout=0.5
                ).close()
                break
            except OSError:
                time.sleep(0.1)
        subprocess.run(["node", "smoke.mjs"], cwd=root / "frontend", check=True)
    finally:
        server.should_exit = True
        thread.join()
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(folder)
