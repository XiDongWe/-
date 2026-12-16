"""Prepare shared offline Japanese speech resources. No package code is executed here."""

from pathlib import Path
import hashlib, tarfile, zipfile
import httpx

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".temp"
OUT = ROOT / "frontend/public/voice"


def source(filename, url, expected):
    path = CACHE / filename
    if not path.exists():
        r = httpx.get(url, follow_redirects=True, timeout=150)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != expected:
            raise ValueError(filename)
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(filename)
    return path


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    runtime = source(
        "jtalk.tgz",
        "https://registry.npmjs.org/wasm_open_jtalk/-/wasm_open_jtalk-0.0.1.tgz",
        "a5473360c303017772f514d149b4ce8e934e0140fadc8c5b61a81d9bba26598a",
    )
    data = source(
        "jtalk.whl",
        "https://files.pythonhosted.org/packages/e2/96/3e29ad3a1a90de0822c9abc5f68acc98ccfe2c27b62692a1d2e2a762fabb/pyopenjtalk_plus-0.4.1.post10-cp312-cp312-win_amd64.whl",
        "c3c033fae4ef69311885781191bf213662e56f19ec415736e05b26f60a20e5d6",
    )
    with tarfile.open(runtime) as z:
        for name in ["js/open_jtalk.wasm", "LICENSE"]:
            (OUT / Path(name).name).write_bytes(z.extractfile("package/" + name).read())
        # Keep Emscripten's MEMFS in the web worker instead of the Node filesystem.
        engine = (
            z.extractfile("package/js/open_jtalk.js").read().decode().split("\n", 1)[1]
        )
        check = 'throw new Error("NODERAWFS is currently only supported on Node.js environment.")'
        assert engine.count(check) == 1
        (OUT / "engine.js").write_text(engine.replace(check, ""), encoding="utf8")
    with zipfile.ZipFile(data) as z:
        for name in [
            "char.bin",
            "matrix.bin",
            "sys.dic",
            "unk.dic",
            "COPYING",
            "mei_normal.htsvoice",
            "LICENSE_mei_normal.htsvoice",
        ]:
            folder = "htsvoice/" if name.endswith("htsvoice") else "dictionary/"
            (OUT / name).write_bytes(z.read("pyopenjtalk/" + folder + name))
    (OUT / "worker.js").write_bytes((ROOT / "apps/voice-worker.js").read_bytes())


if __name__ == "__main__":
    prepare()
