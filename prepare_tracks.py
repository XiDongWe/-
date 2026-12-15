"""Generate audio for the fixed desktop sample lessons only."""

import concurrent.futures, hashlib, time
from pathlib import Path
from backend.tracks import LESSONS
from backend.extra import EXTRA
from backend.vocab import PACKS, entries
from gtts import gTTS
import edge_tts

voices = {
    "en": "en-US-GuyNeural",
    "ja": "ja-JP-KeitaNeural",
    "ko": "ko-KR-InJoonNeural",
}
texts = {
    (code[:2], line.split("|")[i])
    for code, body in [*LESSONS.items(), *EXTRA.items()]
    for line in body.splitlines()[1:]
    for i in (0, 4)
}
texts.update((code[:2], e["word"]) for code in PACKS for e in entries(code))
texts.update([("ja", "こんにちは。"), ("en", "Hello.")])


def make(task):
    lang, text, male = task
    path = (
        Path("backend/audio")
        / ("male" if male else "")
        / (hashlib.sha256(text.encode()).hexdigest() + ".mp3")
    )
    if path.exists():
        return
    for delay in [1, 4, 9]:
        try:
            if male:
                content = b"".join(
                    c["data"]
                    for c in edge_tts.Communicate(
                        text, voices[lang], connect_timeout=12, receive_timeout=20
                    ).stream_sync()
                    if c["type"] == "audio"
                )
            else:
                content = b"".join(gTTS(text, lang=lang, timeout=15).stream())
            if len(content) > 900:
                path.write_bytes(content)
                return
        except Exception:
            time.sleep(delay)
    print("Failed", lang, text, male, flush=True)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        list(
            pool.map(make, [(l, t, m) for l, t in sorted(texts) for m in [False, True]])
        )
    print(len(texts) * 2)
