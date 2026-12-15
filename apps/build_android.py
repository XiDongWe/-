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
from backend.main import preview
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
    assets = build / "assets"
    shutil.copytree(ROOT / "frontend/dist", assets)
    shutil.copytree(ROOT / "backend/audio", assets / "audio")
    for name, obj in [
        ("starter", preview()),
        ("course-schema", Course.model_json_schema()),
    ]:
        (assets / (name + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False), encoding="utf-8"
        )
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
        assert "assets/index.html" in z.namelist() and "classes.dex" in z.namelist()
        audio = ROOT / "backend/audio"
        expected = {"assets/audio/" + p.relative_to(audio).as_posix() for p in audio.rglob("*.mp3")}
        assert expected and expected == {p for p in z.namelist() if p.endswith(".mp3")}
    print(apk)
