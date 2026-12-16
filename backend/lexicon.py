"""Read-only Windows sidecar. Candidate forms never pass for exact headwords."""

from contextlib import closing
from pathlib import Path
import json, sqlite3, sys, unicodedata, re
from .kana import dictionary, hiragana
from .offline_bank import load
from functools import lru_cache

DB = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1] / "release"
) / "lexicon.sqlite"
NAMES = {
    "ko": "韩国国立国语院 · 韩国语基础词典",
    "ja": "EDRDG · JMdict（日英）",
    "en": "ECDICT · 英汉",
}
KINDS = ["词头", "读音", "词典活用形", "中文反查"]
POS = dict(
    zip(
        "명사 동사 형용사 부사 관형사 대명사 조사 감탄사 수사 의존명사 보조동사 보조형용사 접사 어미".split(),
        "名词 动词 形容词 副词 冠形词 代词 助词 感叹词 数词 依存名词 补助动词 补助形容词 词缀 词尾".split(),
    )
)
TAGS = {
    "n": "名词",
    "v1": "一段动词",
    "vs": "する动词",
    "adj-i": "い形容词",
    "adj-na": "な形容词",
    "adv": "副词",
    "exp": "表达",
    "prt": "助词",
    "pn": "代词",
    "vi": "自动词",
    "vt": "他动词",
    "uk": "常用假名",
    "int": "感叹词",
    "suf": "后缀",
    "pref": "前缀",
    "vk": "カ变动词",
}


def key(text):
    return hiragana(
        " ".join(
            unicodedata.normalize("NFKC", text).casefold().replace("’", "'").split()
        )
    )


def korean_forms(q):
    # Match the actual connective recorded by KRDict, including irregular
    # stems such as 들어 (듣다), 추워 (춥다) and 예뻐 (예쁘다).
    if q.endswith("요"):
        yield q[:-1]
    for suffix in ("어요", "어", "습니다", "다", "고", "지만", "네요", "는데"):
        if q.endswith(suffix) and len(q) > len(suffix):
            past = q[: -len(suffix)]
            code = ord(past[-1])
            if 0xAC00 <= code <= 0xD7A3 and (code - 0xAC00) % 28 == 20:
                yield past[:-1] + chr(code - 20)


def candidates(lang, q):
    if lang == "ja" and len(q) <= 64:
        parts = list(dictionary().tokenizer().tokenize(q))
        if (
            parts
            and parts[0].part_of_speech()[0] in ("動詞", "形容詞", "名詞")
            and all(t.part_of_speech()[0] in ("助動詞", "助詞") for t in parts[1:])
        ):
            yield key(parts[0].dictionary_form())
    if lang == "ko":
        for suffix in ("세요", "셨어요", "십니다"):
            if q.endswith(suffix):
                stem = q[: -len(suffix)]
                yield stem + "다"
                if stem.endswith("으"):
                    yield stem[:-1] + "다"
        for particle in (
            "에서는",
            "에서",
            "에게",
            "으로",
            "부터",
            "까지",
            "하고",
            "은",
            "는",
            "이",
            "가",
            "을",
            "를",
            "에",
            "도",
            "와",
            "과",
            "로",
        ):
            if q.endswith(particle) and len(q) > len(particle):
                yield q[: -len(particle)]
        for end in (
            "었습니다",
            "았습니다",
            "었어요",
            "았어요",
            "었어",
            "았어",
            "어요",
            "아요",
            "습니다",
            "고",
            "지",
            "는",
            "은",
            "을",
            "었고",
            "았다",
            "었다",
        ):
            if q.endswith(end) and len(q) > len(end):
                yield q[: -len(end)] + "다"
        for end, base in [
            ("했어요", "하다"),
            ("했어", "하다"),
            ("해요", "하다"),
            ("했습니다", "하다"),
            ("합니다", "하다"),
            ("했다", "하다"),
            ("했는데", "하다"),
            ("갔어요", "가다"),
            ("가요", "가다"),
            ("왔어요", "오다"),
            ("봐요", "보다"),
            ("봤어요", "보다"),
            ("돼요", "되다"),
            ("됐어요", "되다"),
        ]:
            if q.endswith(end):
                yield q[: -len(end)] + base


@lru_cache(maxsize=1)
def japanese_gloss():
    return {i["text"]: i for i in load("ja", "words")}


def describe(d, lang):
    if lang == "ko":
        d["pos"] = POS.get(d["pos"], d["pos"])
        d["meaning"] = "；".join(
            x["title"] or x["definition"] or x["original"] for x in d["senses"]
        )
    else:
        if lang == "ja":

            def trans(m):
                return (
                    "【"
                    + "、".join(
                        TAGS.get(v, "五段动词" if v.startswith("v5") else v)
                        for v in m[1].split(", ")
                    )
                    + "】"
                )

            d["senses"] = [re.sub(r"^\[([^\]]+)\]", trans, v) for v in d["senses"]]
            item = japanese_gloss().get(d["text"])
            if item and (
                not item.get("reading") or key(item["reading"]) == key(d["reading"])
            ):
                d["supplement"] = item["meaning"]
        d["meaning"] = "；".join(d["senses"])
    d["source"] = NAMES[lang]
    return d


def lookup(lang, query):
    q = key(query).strip("。！？!?,，").rstrip(".")
    result = dict(source=NAMES[lang], entries=[], near=[], available=False)
    if not DB.is_file():
        return result
    try:
        with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as db:
            meta = dict(db.execute("select name,value from meta"))
            result.update(
                available=True,
                count=int(meta[lang]),
                license=meta["license"] if lang == "en" else "",
            )
            if not q:
                return result
            visited = set()

            def match(k, derived=False, connective=False):
                rows = db.execute(
                    "SELECT id,kind FROM terms WHERE lang=? AND key=? ORDER BY kind,priority,id LIMIT 48",
                    (lang, k),
                )
                for uid, kind in rows:
                    if uid in visited or derived and kind != (2 if connective else 0):
                        continue
                    entry = json.loads(
                        db.execute(
                            "SELECT body FROM entries WHERE id=?", (uid,)
                        ).fetchone()[0]
                    )
                    if derived and lang == "ko" and (connective or k.endswith("다")):
                        if entry.get("pos") not in (
                            "동사",
                            "형용사",
                            "보조 동사",
                            "보조 형용사",
                        ):
                            continue
                    visited.add(uid)
                    entry.update(id=uid, match="推测原形" if derived else KINDS[kind])
                    result["entries"].append(describe(entry, lang))

            match(q)
            if lang == "en":
                result["entries"].sort(
                    key=lambda e: (e["match"] != "词头", e["text"] != query.strip())
                )
            if (
                lang == "en"
                and result["entries"]
                and result["entries"][0]["match"] == "中文反查"
            ):

                def relevance(entry):
                    first = re.sub(r"^[a-z. /]+\. *", "", entry["senses"][0])
                    return (not first.startswith(q), entry["meaning"].find(q))

                result["entries"].sort(key=relevance)
            if lang == "ko" and not result["entries"]:
                for form in korean_forms(q):
                    match(form, True, True)
            if not result["entries"] or result["entries"][0]["match"] == "推测原形":
                for form in dict.fromkeys(candidates(lang, q)):
                    if form != q:
                        match(form, True)
            if not result["entries"]:
                # Return suggestions as choices only, never as the definition.
                for k, t in db.execute(
                    "SELECT key,kind FROM terms WHERE lang=? AND key>? AND key<? ORDER BY key LIMIT 160",
                    (lang, q, q + chr(0x10FFFF)),
                ):
                    if t in (0, 1) and k not in result["near"]:
                        result["near"].append(k)
                    if len(result["near"]) >= 8:
                        break
    except (OSError, sqlite3.Error, KeyError, ValueError):
        result.update(available=False, entries=[], near=[])
    return result
