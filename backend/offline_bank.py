"""Local Chinese glosses and bilingual examples. See bank/NOTICE.md."""

from functools import lru_cache
from pathlib import Path
from .tracks import TRACKS

BANK = Path(__file__).with_name("bank")


def band(code):
    lang, track, level = TRACKS[code]
    group = [k for k, v in TRACKS.items() if v[:2] == (lang, track)]
    pos = group.index(code)
    if lang == "en" and track == "CET":
        return (0.38, 0.67)[pos]
    return pos / len(group)


@lru_cache(maxsize=12)
def load(lang, kind):
    path = BANK / f"{lang}-{kind}.tsv"
    result = []
    for row in path.read_text(encoding="utf8").splitlines():
        text, meaning, *meta = row.split("	")
        item = dict(text=text, meaning=meaning)
        if kind == "words":
            item["source"] = "中文维基词典 · 词频估级"
            if meta[0] != "-":
                item["reading"] = meta[0]
        elif kind == "grammar":
            rule, ko, zh = meta
            item.update(source="句型练习", rule=rule, example=dict(ko=ko, zh=zh))
        elif kind == "sentences":
            original, author, translation, translator = meta
            item["source"] = (
                f"Tatoeba · {author} #{original} / {translator} #{translation}"
            )
        else:
            item["source"] = "句型替换练习"
        result.append(item)
    return result


def extra(code):
    lang = TRACKS[code][0]
    start = band(code)
    for k in ("words", "grammar", "sentences", "drills"):
        rows = load(lang, k)
        offset = int(len(rows) * start)
        for row in rows[offset:] + rows[:offset]:
            yield ("sentences" if k == "drills" else k), row
