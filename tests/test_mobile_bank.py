import json
import unicodedata

from apps.mobile_graded import ROOT, TRACKS, syllabus


def test_mobile_courses():
    for lang, minimum in [("ko", 900), ("ja", 500), ("en", 300)]:
        parts = dict(
            json.loads(line)
            for line in (ROOT / f"{lang}-parts.jsonl")
            .read_text(encoding="utf8")
            .splitlines()
        )
        exam = {}
        grammar = set()
        for code, (language, route, _) in TRACKS.items():
            if language != lang:
                continue
            sets = {kind: set() for kind in ("words", "grammar", "sentences")}
            for kind, item in syllabus(code):
                key = " ".join(
                    unicodedata.normalize("NFKC", item["text"])
                    .replace("’", "'")
                    .lower()
                    .split()
                ).rstrip("。！？.!?")
                assert key and item["meaning"].strip()
                sets[kind].add(key)
                if route != "日常":
                    assert exam.setdefault((kind, key), code) == code
                if kind != "words":
                    text = (
                        item["text"] if kind == "sentences" else item["example"]["ko"]
                    )
                    assert parts.get(text), (code, text)
            assert len(sets["words"]) >= 40
            assert len(sets["grammar"]) >= 10
            assert len(sets["sentences"]) >= 30
            grammar.update(sets["grammar"])
        assert len(grammar) >= minimum
