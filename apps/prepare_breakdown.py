"""Precompute offline morphology for Android. Requires kiwipiepy, nltk and Sudachi."""

import re, sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apps.mobile_graded import ROOT, TRACKS, syllabus


def collect(lang):
    return sorted(
        {
            item["text"] if k == "sentences" else item["example"]["ko"]
            for code in TRACKS
            if code.startswith(lang)
            for k, item in syllabus(code)
            if k in ("sentences", "grammar")
        }
    )


def korean(lines):
    from kiwipiepy import Kiwi

    kiwi = Kiwi(num_workers=2)
    for text, tokens in zip(lines, kiwi.tokenize(lines)):
        parts = []
        for m in re.finditer(r"\S+", text):
            notes = []
            for t in tokens:
                if m.start() <= t.start < m.end() and not t.tag.startswith("S"):
                    tag = t.tag.split("-")[0]
                    notes.append((t.form, tag))
            if notes:
                parts.append((m[0], notes))
        yield parts


def japanese(lines):
    from backend.kana import dictionary

    tokenizer = dictionary().tokenizer()
    for line in lines:
        parts = []
        for t in tokenizer.tokenize(line):
            pos, sub = t.part_of_speech()[:2]
            if pos in ("補助記号", "空白", "記号"):
                continue
            parts.append(
                (t.surface(), [(t.dictionary_form(), sub if pos == "助詞" else pos)])
            )
        yield parts


def english(lines):
    import nltk
    from nltk.tokenize import TreebankWordTokenizer

    tk = TreebankWordTokenizer()
    for line, tokens in zip(lines, nltk.pos_tag_sents([tk.tokenize(s) for s in lines])):
        yield [(w, [(w.lower(), pos)]) for w, pos in tokens if re.search("[a-zA-Z]", w)]


if __name__ == "__main__":
    for lang in sys.argv[1:] or ("ko", "ja", "en"):
        lines = collect(lang)
        fn = dict(ko=korean, ja=japanese, en=english)[lang]
        # Keep punctuation in the actual sentence, not as separate grammar chips.
        result = dict(zip(lines, fn(lines), strict=True))
        assert len(result) == len(lines)
        with (ROOT / (lang + "-parts.jsonl")).open("w", encoding="utf8") as out:
            for key, val in result.items():
                print(
                    json.dumps([key, val], ensure_ascii=False, separators=(",", ":")),
                    file=out,
                )
        print(lang, len(lines), flush=True)
