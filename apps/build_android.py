"""Build a signed personal APK with JDK 17 and Android SDK 35, from project root."""

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.main import card
from backend.tracks import TRACKS, LANGS, label
from backend.cards import builtin
from backend.daily import stock
from backend.offline_bank import BANK, band, load
from backend.kana import ruby, KANJI
from backend.models import Course

sdk = Path(os.getenv("ANDROID_HOME", Path.home() / "AppData/Local/Android/Sdk"))
tools = Path(os.getenv("HARU_TOOLS", sdk / "build-tools/35.0.0"))
jar = Path(os.getenv("HARU_ANDROID_JAR", sdk / "platforms/android-35/android.jar"))
if not tools.is_dir():
    tools = ROOT / ".temp/build-tools_r35_windows/android-15"
if not jar.is_file():
    jar = ROOT / ".temp/platform-35_r02/android-35/android.jar"
(ROOT / ".temp").mkdir(exist_ok=True)
out = ROOT / "release"
out.mkdir(exist_ok=True)
apk = out / "Haru-vivo.apk"
keys = Path(os.environ["LOCALAPPDATA"]) / "Haru" / "Signing"
keys.mkdir(parents=True, exist_ok=True)
store = keys / "haru.p12"
password = keys / "password"
if not store.exists():
    if password.exists():
        raise RuntimeError("Restore the existing signing key before rebuilding")
    password.write_text(secrets.token_urlsafe(36), encoding="ascii")
env = dict(os.environ, HARU_SIGNING=password.read_text(encoding="ascii").strip())


def run(*args):
    cmd = [str(v) for v in args]
    for i, v in enumerate(cmd[1:], 1):
        if v.startswith(str(ROOT) + os.sep):
            cmd[i] = os.path.relpath(v, ROOT)
    subprocess.run(cmd, check=True, env=env, cwd=ROOT)


if not store.exists():
    run(
        "keytool",
        "-genkeypair",
        "-alias",
        "haru",
        "-keystore",
        store,
        "-storepass:env",
        "HARU_SIGNING",
        "-keypass:env",
        "HARU_SIGNING",
        "-keyalg",
        "RSA",
        "-keysize",
        "3072",
        "-validity",
        "10000",
        "-dname",
        "CN=Haru Personal",
    )
with tempfile.TemporaryDirectory(dir=ROOT / ".temp") as tmp:
    build = Path(tmp)
    classes = build / "classes"
    classes.mkdir()
    res = build / "res/drawable-nodpi"
    res.mkdir(parents=True)
    shutil.copy(ROOT / "apps/haru.png", res)
    run(sys.executable, ROOT / "apps/prepare_voice.py")
    if not (out / "lexicon.sqlite").exists():
        run(sys.executable, ROOT / "apps/build_lexicon.py")
    assets = build / "assets"
    subprocess.run(
        [
            "npm.cmd",
            "run",
            "build",
            "--",
            "--config",
            "vite.windows.ts",
            "--outDir",
            str(assets),
            "--emptyOutDir",
        ],
        cwd=ROOT / "frontend",
        check=True,
        env=env,
    )
    shutil.copytree(ROOT / "backend/audio", assets / "audio")
    notices = [
        BANK / "NOTICE.md",
        ROOT / "apps/mobile_bank/NOTICE.md",
        BANK / "graded/ECDICT-LICENSE.txt",
    ]
    (assets / "NOTICE.md").write_text(
        "\n\n".join(path.read_text(encoding="utf8") for path in notices),
        encoding="utf8",
    )
    extra = build / "data"
    extra.mkdir()

    def bundle(name, obj):
        folder = (
            extra
            if name.startswith(("parts-", "grade-")) or name == "readings"
            else assets
        )
        (folder / (name + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
        )

    from backend.lexicon import NAMES, KINDS, POS, TAGS

    bundle("dictionary-info", dict(names=NAMES, kinds=KINDS, pos=POS, tags=TAGS))
    bundle("course-schema", Course.model_json_schema())
    tracks = []
    readings = {}

    def annotate(text, hint=""):
        if KANJI.search(text) and (hint or text not in readings):
            readings[text] = ruby(text, hint)

    for code, (lang, track, level) in TRACKS.items():
        tracks.append(
            dict(
                code=code,
                lang=lang,
                language=LANGS[lang],
                track=track,
                level=level,
                title=label(code),
                band=band(code),
            )
        )
        bundle(
            "route-" + code,
            dict(
                lessons=[card(code, i) for i in range(2)],
                cards=list(builtin(code).values()),
                stock=stock(code),
            ),
        )
        if lang == "ja":
            for kind, x in stock(code):
                annotate(x["text"], x.get("reading", ""))
                if x.get("example"):
                    annotate(x["example"]["ko"])
    from apps.mobile_graded import ROOT as mobile_bank, syllabus
    import unicodedata

    for code, (lang, track, level) in TRACKS.items():
        grouped = {k: {} for k in ("words", "grammar", "sentences")}
        for k, item in syllabus(code):
            key = " ".join(
                unicodedata.normalize("NFKC", item["text"])
                .replace("’", "'")
                .lower()
                .split()
            ).rstrip("。！？.!?")
            grouped[k].setdefault(key, item)
            if lang == "ja":
                annotate(item["text"], item.get("reading", ""))
                if item.get("example"):
                    annotate(item["example"]["ko"])
        for k, items in grouped.items():
            bundle("grade-" + code + "-" + k, list(items.values()))
    for lang in LANGS:
        parts = dict(
            json.loads(line)
            for line in (mobile_bank / f"{lang}-parts.jsonl")
            .read_text(encoding="utf8")
            .splitlines()
        )
        bundle("parts-" + lang, parts)
    bundle("routes", tracks)
    for lang in LANGS:
        for kind in ("words", "grammar", "sentences", "drills"):
            rows = load(lang, kind)
            bundle(lang + "-" + kind, rows)
            if lang == "ja":
                for x in rows:
                    annotate(x["text"])
                    if x.get("example"):
                        annotate(x["example"]["ko"])
    bundle("readings", readings)
    aapt = tools / "aapt2.exe"
    run(aapt, "compile", "--dir", build / "res", "-o", build / "res.zip")
    run(
        aapt,
        "link",
        "-I",
        jar,
        "--manifest",
        ROOT / "apps/AndroidManifest.xml",
        "-A",
        assets,
        "-o",
        build / "app.apk",
        build / "res.zip",
    )
    run(
        "javac",
        "-encoding",
        "UTF-8",
        "-source",
        "8",
        "-target",
        "8",
        "-bootclasspath",
        str(jar) + os.pathsep + str(tools / "core-lambda-stubs.jar"),
        "-d",
        classes,
        ROOT / "apps/MainActivity.java",
        ROOT / "apps/Lexicon.java",
    )
    run(
        "java",
        "-cp",
        tools / "lib/d8.jar",
        "com.android.tools.r8.D8",
        "--min-api",
        "26",
        "--lib",
        jar,
        "--output",
        build,
        *classes.rglob("*.class"),
    )
    with zipfile.ZipFile(build / "app.apk", "a") as z:
        z.write(build / "classes.dex", "classes.dex")
        for path in sorted(extra.glob("*.json")):
            z.write(
                path,
                "assets/" + path.name,
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=3,
            )
        z.write(
            out / "lexicon.sqlite",
            "assets/lexicon.sqlite",
            compress_type=zipfile.ZIP_DEFLATED,
            compresslevel=3,
        )
    run(tools / "zipalign.exe", "-f", "4", build / "app.apk", build / "aligned.apk")
    signer = ["java", "-jar", tools / "lib/apksigner.jar"]
    run(
        *signer,
        "sign",
        "--ks",
        store,
        "--ks-pass",
        "env:HARU_SIGNING",
        "--v4-signing-enabled",
        "false",
        "--out",
        apk,
        build / "aligned.apk",
    )
    run(*signer, "verify", "--verbose", apk)
    run(tools / "zipalign.exe", "-c", "4", apk)
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        for item in (
            "lexicon.sqlite",
            "parts-ja.json",
            "parts-en.json",
            "parts-ko.json",
            "grade-ko-grammar.json",
            "voice/engine.js",
            "voice/open_jtalk.wasm",
            "voice/sys.dic",
            "voice/worker.js",
            "voice/mei_normal.htsvoice",
        ):
            assert z.getinfo("assets/" + item).file_size > 500
        assert "assets/index.html" in z.namelist() and "classes.dex" in z.namelist()
        assert all(f"assets/route-{code}.json" in z.namelist() for code in TRACKS)
        audio = ROOT / "backend/audio"
        expected = {
            "assets/audio/" + p.relative_to(audio).as_posix()
            for p in audio.rglob("*.mp3")
        }
        assert expected and expected == {p for p in z.namelist() if p.endswith(".mp3")}
    print(apk)
