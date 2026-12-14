"""Rebuild fixed lesson and Hangul clips via gTTS or --male via edge-tts."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import sleep
import sys

male = "--male" in sys.argv
if male:
    import edge_tts
else:
    from gtts import gTTS
from backend.starter import starter

course = starter()
lines = {w["ko"] for w in course["words"]} | {
    w["example"]["ko"] for w in course["words"]
}
lines.update(x["ko"] for g in course["grammar"] for x in g["examples"])
lines.update(x["ko"] for x in course["reading"]["lines"])
lines.add("안녕하세요.")
lines.update("가까나다따라마바빠사싸아자짜차카타파하")
lines.update("아애야얘어에여예오와왜외요우워웨위유으의이")
lines.update("국산옷달밤밥강")
lines.update(ch for w in course["words"] for ch in w["ko"] if "가" <= ch <= "힣")
root = Path("backend/audio/male" if male else "backend/audio")
root.mkdir(exist_ok=True)


def build(line):
    target = root / (sha256(line.encode()).hexdigest() + ".mp3")
    if target.exists():
        return
    for i in range(3):
        try:
            if male:
                audio = b"".join(
                    c["data"]
                    for c in edge_tts.Communicate(
                        line, "ko-KR-InJoonNeural"
                    ).stream_sync()
                    if c["type"] == "audio"
                )
            else:
                audio = b"".join(gTTS(line, lang="ko", timeout=12).stream())
            if len(audio) > 1000:
                target.write_bytes(audio)
                return
        except Exception:
            sleep(3 + i)
    print("Failed:", line)


with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(build, sorted(lines)))
print(len(list(root.glob("*.mp3"))), len(lines))
