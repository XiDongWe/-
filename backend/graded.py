"""Desktop daily syllabus. Browsing, imports and optional AI lessons remain separate."""

from functools import lru_cache
import re
from .offline_bank import BANK, load
from .tracks import TRACKS, label

ROOT = BANK / "graded"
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
    result = {k: [] for k in LEVELS[lang]}
    for line in (ROOT / f"{lang}.tsv").read_text(encoding="utf8").splitlines():
        level, text, meaning, reading, ref = line.split("\t")
        result[level].append(
            dict(
                text=text,
                meaning=meaning,
                reading=reading,
                source=SOURCES[lang] + (" #" + ref if lang == "ko" else ""),
            )
        )
    return result


@lru_cache(maxsize=1)
def grammar():
    result = {}
    for line in (ROOT / "grammar.txt").read_text(encoding="utf8").splitlines():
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
    result["enadvanced"] = result["en6"]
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

    rows = sorted(load(lang, "sentences"), key=score)
    return {
        k: rows[i * len(rows) // len(levels) : (i + 1) * len(rows) // len(levels)]
        for i, k in enumerate(levels)
    }


@lru_cache(maxsize=22)
def syllabus(code):
    lang = TRACKS[code][0]
    result = []
    for level in bands(code):

        def add(kind, item):
            result.append(
                (
                    kind,
                    dict(item, source=f"{label(code)} · 参考分级 · " + item["source"]),
                )
            )

        for w in vocab(lang)[level]:
            add("words", w)
        for g in grammar()[lang + level]:
            add("grammar", g)
            ex = g["example"]
            add("sentences", dict(text=ex["ko"], meaning=ex["zh"], source=g["text"]))
        for x in sentences(lang)[level]:
            add("sentences", x)
    return result
