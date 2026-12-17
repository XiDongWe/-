"""Self-contained Windows app. A private WebView2 window owns a loopback API."""

import os
import sys
import socket
import threading
import time
import traceback
from pathlib import Path


def launch():
    import webview
    import uvicorn

    webview.settings["ALLOW_DOWNLOADS"] = True

    root = (
        Path(sys.executable).parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[1]
    )
    if root.name == "release" and (root.parent / "backend" / "db.py").exists():
        root = root.parent
    home = Path(os.environ["LOCALAPPDATA"]) / "Haru"
    home.mkdir(exist_ok=True)
    local = root / "data" / "study.sqlite"
    if (root / "backend" / "db.py").exists():
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
        default = local
    else:
        default = home / "study.sqlite"
    os.environ.setdefault("STUDY_DB", str(default))
    from backend.main import app
    from backend.db import path
    from fastapi.responses import HTMLResponse

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                log_config=None,
                access_log=False,
                loop="asyncio",
                http="h11",
                ws="none",
            )
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        for _ in range(300):
            if server.started:
                break
            if not thread.is_alive():
                break
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("本地服务无法启动，请检查数据库。")
        url = f"http://127.0.0.1:{port}/"
        try:
            if "--smoke" in sys.argv:
                import urllib.request
                import urllib.parse
                import json
                import hashlib

                assert "Haru" in urllib.request.urlopen(url).read().decode()
                assert (
                    json.load(urllib.request.urlopen(url + "api/starter"))["words"][0][
                        "ko"
                    ]
                    == "약속"
                )
                assert (
                    len(
                        json.load(urllib.request.urlopen(url + "api/tracks"))["options"]
                    )
                    == 22
                )
                if getattr(sys, "frozen", False):
                    for lang, term in [
                        ("ko", "학교"),
                        ("ja", "食べました"),
                        ("en", "went"),
                    ]:
                        req = urllib.request.Request(
                            url + "api/lexicon?q=" + urllib.parse.quote(term),
                            headers={"X-Track": lang},
                        )
                        assert json.load(urllib.request.urlopen(req))["entries"]
                assert len(json.load(urllib.request.urlopen(url + "api/cards"))) == 33
                daily_request = urllib.request.Request(
                    url + "api/daily",
                    data=b"{}",
                    headers={"Content-Type": "application/json", "X-Study": "1"},
                )
                assert json.load(urllib.request.urlopen(daily_request))["sentences"]
                kana_request = urllib.request.Request(
                    url + "api/kana",
                    data=json.dumps({"rows": [["学校", ""]]}).encode(),
                    headers={"Content-Type": "application/json", "X-Study": "1"},
                )
                assert (
                    json.load(urllib.request.urlopen(kana_request))[0][0][1]
                    == "がっこう"
                )
                catalog = json.load(urllib.request.urlopen(url + "api/offline"))
                assert len(catalog) == 18 and catalog[1]["words"][0]["ko"] == "빵"
                request = urllib.request.Request(
                    url + "api/sound",
                    data=json.dumps({"text": "약속"}).encode(),
                    headers={"Content-Type": "application/json", "X-Study": "1"},
                )
                assert len(urllib.request.urlopen(request).read()) > 1000
                if "--window-test" not in sys.argv:
                    return
            window = webview.create_window(
                "Haru · 多语言学习",
                url,
                width=1260,
                height=860,
                min_size=(420, 620),
                background_color="#edf7fc",
                hidden="--window-test" in sys.argv,
            )

            def ready():
                if "--window-test" in sys.argv:
                    try:
                        for _ in range(100):
                            if (
                                window.evaluate_js(
                                    "document.querySelectorAll('.dashboard .tiles button').length"
                                )
                                == 3
                            ):
                                Path(os.environ["HARU_TEST_RESULT"]).write_text("OK")
                                break
                            time.sleep(0.15)
                    finally:
                        window.destroy()

            window.events.loaded += ready
            webview.start(
                gui="edgechromium",
                private_mode=False,
                storage_path=str(home / "WebView"),
            )
        finally:
            server.should_exit = True
            thread.join(6)


if __name__ == "__main__":
    try:
        launch()
    except Exception:
        import ctypes

        log = Path(os.environ["LOCALAPPDATA"]) / "Haru" / "startup.log"
        log.parent.mkdir(exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        if "--smoke" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(
                None, "启动失败。诊断记录位于 " + str(log), "Haru", 16
            )
        sys.exit(1)
