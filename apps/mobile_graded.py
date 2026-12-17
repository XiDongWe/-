"""Android daily syllabus. Browsing, imports and optional AI lessons remain separate."""

from functools import lru_cache
import re
from backend.offline_bank import load, BANK
from backend.tracks import TRACKS, label

from pathlib import Path

ROOT = Path(__file__).with_name("mobile_bank")
# Levels ordered from beginner to advanced. Daily routes combine adjacent bands.
LEVELS = {
    "ko": ("1", "2", "3", "4", "5", "6"),
    "ja": ("5", "4", "3", "2", "1"),
    "en": ("basic", "middle", "4", "6", "advanced"),
}
DAILY = {
    "ko": (("1", "2"), ("3", "4"), ("5", "6")),
    "ja": (("5", "4"), ("3",), ("2", "1")),
    "en": (("basic",), ("middle",), ("advanced",)),
}
SOURCES = {"ko": "韩国语基础词典", "ja": "OpenJLPT × 中文维基词典", "en": "ECDICT"}


def bands(code):
    lang, route, level = TRACKS[code]
    if route != "日常":
        return (code.split("-")[1],)
    return DAILY[lang][("入门", "进阶", "高阶").index(level)]


@lru_cache(maxsize=3)
def vocab(lang):
    result = {k: [] for k in (*LEVELS[lang], "middle", "advanced")}
    for line in (ROOT / f"{lang}.tsv").read_text(encoding="utf8").splitlines():
        level, text, meaning, reading, ref = line.split("\t")
        result[level].append(
            dict(
                text=text,
                meaning=meaning,
                reading=reading,
                source=(
                    "JMdict × 中文维基词典"
                    if ref.startswith("JMdict-")
                    else SOURCES[lang]
                )
                + (" #" + ref if lang == "ko" else ""),
            )
        )
    return result


@lru_cache(maxsize=1)
def grammar():
    result = {}
    for line in (BANK / "graded/grammar.txt").read_text(encoding="utf8").splitlines():
        if line.startswith("["):
            name, *indices = line.split()
            name = name[1:-1]
            items = result[name] = [load(name[:2], "grammar")[int(i)] for i in indices]
        elif line:
            text, meaning, rule, ko, zh = line.split("|")
            items.append(
                dict(
                    text=text,
                    meaning=meaning,
                    rule=rule,
                    example=dict(ko=ko, zh=zh),
                    source="句型练习",
                )
            )
    # Advanced general English uses the advanced construction set.
    result["enadvanced"] = []
    for lang in LEVELS:
        for line in (
            (ROOT / f"{lang}-patterns.tsv").read_text(encoding="utf8").splitlines()
        ):
            level, text, meaning, rule, ex, translation, ref = line.split("\t")
            source = "Haru · 句型练习"
            if ref != "Haru":
                source = (
                    "韩国语基础词典 #" + ref
                    if lang == "ko"
                    else "OpenJLPT · 例句译文为机器翻译"
                )
            result[lang + level].append(
                dict(
                    text=text,
                    meaning=meaning,
                    rule=rule,
                    example=dict(ko=ex, zh="" if translation == "-" else translation),
                    source=source,
                )
            )
    result["enadvanced"] = result["en6"] + result["enadvanced"]
    # Spread grammar families across sessions instead of consecutive variations.
    for k, items in result.items():
        first = items[:3]
        rest = items[3:]
        if k.startswith("en"):
            rest = [v for i in range(8) for v in rest[i::8]]
        result[k] = first + rest
    return result


@lru_cache(maxsize=3)
def sentences(lang):
    # Grade bilingual examples once. Length, clauses, vocabulary and morphology
    # contribute separately, so long strings of elementary words don't dominate.
    levels = LEVELS[lang]
    ranks = {x["text"]: i for i, k in enumerate(levels) for x in vocab(lang)[k]}
    if lang == "ja":
        from sudachipy import dictionary

        tokenizer = dictionary.Dictionary(dict="small").tokenizer()

    def score(item):
        text = item["text"]
        if lang == "ja":
            tokens = [
                t.dictionary_form()
                for t in tokenizer.tokenize(text)
                if t.part_of_speech()[0] in ("名詞", "動詞", "形容詞", "副詞")
            ]
            length = len(text) / 4
            clauses = len(
                re.findall(
                    "けれど|なら|のに|ので|ても|ため|限り|ながら|という|わけ|ば|、",
                    text,
                )
            )
        elif lang == "ko":
            tokens = [
                re.sub("(에서|에게|으로|은|는|이|가|을|를|에|도|의)$", "", t)
                for t in re.findall("[가-힣]+", text)
            ]
            length = len(tokens) / 1.6
            clauses = len(
                re.findall(
                    "지만|도록|면서|니까|거든|는데|더라도|으면|때문|라고|다가|위해|해서|고 ",
                    text,
                )
            )
        else:
            tokens = re.findall("[a-z]+", text.lower())
            length = len(tokens) / 2
            clauses = len(
                re.findall(
                    r"\b(if|although|even|which|whose|that|whether|unless|despite|since|because|while|would|could|had)\b",
                    text.lower(),
                )
            )
        known = [ranks[w] for w in tokens if w in ranks]
        return (
            length
            + 1.3 * clauses
            + max(known, default=0) * 0.8
            + sum(known) / max(len(tokens), 1)
        )

    seen = {
        x["example"]["ko"].lower().strip("。！？!?. ")
        for k, items in grammar().items()
        if k.startswith(lang)
        for x in items
    }
    pool = []

    def accept(x):
        key = x["text"].lower().strip("。！？!?. ")
        if key and key not in seen:
            seen.add(key)
            pool.append(x)

    for item in load(lang, "sentences"):
        accept(item)
    for line in (ROOT / f"{lang}-extra.tsv").read_text(encoding="utf8").splitlines():
        t, m, source = line.split("\t")
        if lang == "ko" and (
            t.startswith("(") or len(t.split()) < 3 and not t.endswith((".", "!", "?"))
        ):
            continue
        accept(dict(text=t, meaning=m, source=source))
    rows = sorted(pool, key=score)
    return {
        k: rows[i * len(rows) // len(levels) : (i + 1) * len(rows) // len(levels)]
        for i, k in enumerate(levels)
    }


@lru_cache(maxsize=22)
def syllabus(code):
    lang = TRACKS[code][0]
    result = []
    routes = bands(code)
    words = list(routes)
    if lang == "ja" and code in ("ja-mid", "ja-high"):
        words.append("middle" if code == "ja-mid" else "advanced")

    def add(kind, item):
        result.append(
            (kind, dict(item, source=f"{label(code)} · 参考分级 · " + item["source"]))
        )

    for level in words:
        for w in vocab(lang)[level]:
            add("words", w)
    from itertools import zip_longest

    for group in zip_longest(*(grammar()[lang + level] for level in routes)):
        for g in group:
            if g:
                add("grammar", g)
    for level in routes:
        examples = []
        for g in grammar()[lang + level]:
            ex = g["example"]
            if ex["zh"] and "机器翻译" not in g["source"]:
                examples.append(
                    dict(
                        text=ex["ko"],
                        meaning=ex["zh"],
                        rule=g["text"] + " · " + g["rule"],
                        source=g["source"],
                    )
                )
        more = sentences(lang)[level]
        for pair in zip_longest(examples, more):
            for x in pair:
                if x:
                    add("sentences", x)
    return result
