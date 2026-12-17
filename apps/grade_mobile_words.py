"""Rebuild Android vocabulary bands after build_lexicon.py."""

from pathlib import Path
import csv, sqlite3, json, re, hashlib
import httpx

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "backend/bank"
OUT = ROOT / "apps/mobile_bank"
OUT.mkdir(exist_ok=True)
CACHE = ROOT / ".temp"
DB = sqlite3.connect((ROOT / "release/lexicon.sqlite").as_uri() + "?mode=ro", uri=True)


def wiki(lang):
    return {
        w: (m, r)
        for w, m, r, _ in csv.reader(
            (BANK / f"{lang}-words.tsv").open(encoding="utf8"),
            delimiter="\t",
            quoting=csv.QUOTE_NONE,
        )
    }


def dump(lang, groups):
    with (OUT / f"{lang}.tsv").open("w", encoding="utf8", newline="") as f:
        for level, items in groups.items():
            print(lang, level, len(items), [x[0] for x in items[:6]])
            for row in items:
                print(level, *[" ".join(v.split()) for v in row], sep="\t", file=f)


def stable(w):
    return hashlib.sha256(w.encode()).hexdigest()


def korean():
    freq = {w: i for i, w in enumerate(wiki("ko"))}
    groups = {}
    used = set()
    for grade in range(3):
        words = []
        for (body,) in DB.execute(
            "SELECT e.body FROM terms t JOIN entries e ON t.id=e.id WHERE t.lang='ko' AND t.kind=0 AND t.priority=? ORDER BY t.id",
            (grade,),
        ):
            d = json.loads(body)
            w = d["text"]
            if (
                w in used
                or not re.fullmatch("[가-힣]{2,8}", w)
                or d["pos"] not in ("명사", "동사", "형용사", "부사")
            ):
                continue
            if grade == 2 and (
                len(w) < 3
                or d["pos"] == "부사"
                or (d["pos"] == "명사" and not d["origin"])
            ):
                continue
            gloss = "；".join(
                dict.fromkeys(x["title"] for x in d["senses"][:2] if x["title"])
            )
            if not gloss or len(gloss) > 32 or not re.search("[一-龥]", gloss):
                continue
            used.add(w)
            words.append((w, gloss, d["reading"] or w, d["ref"]))
        priority = "학교 친구 학생 시간 이름 선생님 오늘 아침 식사 가족 공부하다 좋아하다 도서관 책상 교실 가방 운동하다 만나다 내일 집에 가다 있다 없다 사람 아니다".split()
        words.sort(
            key=lambda v: (
                priority.index(v[0]) if not grade and v[0] in priority else 100,
                freq.get(v[0], 10000),
                len(v[0]),
                stable(v[0]),
            )
        )
        if grade == 0:
            fixes = {
                "있다": "有，在；待着",
                "가장": "最；一家之主",
                "하나": "一，一个；一体",
            }
            words = [(w, fixes.get(w, m), r, t) for w, m, r, t in words]
        words = words[: (9000 if grade == 2 else 6500)]
        # Preserve the first release's band assignments for previously studied words.
        mid = min(3000, len(words)) // 2
        groups[grade * 2 + 1] = words[:mid] + words[3000::2]
        groups[grade * 2 + 2] = words[mid:3000] + words[3001::2]
    dump("ko", groups)


def japanese():
    words = wiki("ja")
    groups = {}
    used = set()
    for level in range(5, 0, -1):
        path = CACHE / f"vocab-n{level}.csv"
        if not path.exists():
            url = (
                "https://raw.githubusercontent.com/wjdartmouth/JLPT/0d1d3410bec90bd4098a7c72de820543cb4f707c/data/csv/"
                + path.name
            )
            path.write_bytes(httpx.get(url, timeout=60).raise_for_status().content)
        by_word = {r["word"]: r for r in csv.DictReader(path.open(encoding="utf8"))}
        rows = []
        for w, (m, kana) in words.items():
            if w not in by_word or w in used:
                continue
            row = by_word[w]
            if kana != "-" and kana != row["reading"] and re.search("[一-龥]", w):
                continue
            used.add(w)
            rows.append((w, m, row["reading"], row["id"]))
        groups[level] = rows
    # Supplement exact JLPT matches first. Remaining headwords only enter
    # general Japanese, not the JLPT lists.
    from opencc import OpenCC

    cc = OpenCC("t2s")
    from collections import defaultdict

    lex = defaultdict(list)
    for name in ("日语", "日語"):
        for line in (CACHE / "expand" / (name + ".jsonl")).open(encoding="utf8"):
            obj = json.loads(line)
            w = obj["word"]
            if obj.get("pos") not in (
                "noun",
                "adj",
                "verb",
                "adv",
                "conj",
                "pron",
                "intj",
                "num",
                "det",
            ) or not re.fullmatch("[ぁ-ヺ一-龥々ー]{1,9}", w):
                continue
            for sense in obj.get("senses", []):
                if (
                    sense.get("form_of")
                    or sense.get("alt_of")
                    or set(sense.get("tags", [])) & {"obsolete", "archaic", "vulgar"}
                ):
                    continue
                for gloss in sense.get("glosses", []):
                    g = cc.convert(gloss).strip("。 ")
                    if (
                        re.search("[一-龥]", g)
                        and len(g) < 36
                        and not re.search(
                            "拼写|表記|词形|变体|读音|活用|写法|人名|古语|[ぁ-ヺ]|[{}]",
                            g,
                        )
                        and g != w
                        and g not in lex[w]
                    ):
                        lex[w].append(g)
    for level in range(5, 0, -1):
        path = CACHE / f"vocab-n{level}.csv"
        for r in csv.DictReader(path.open(encoding="utf8")):
            w = r["word"]
            if w in used or not lex.get(w):
                continue
            groups[level].append((w, "；".join(lex[w][:2]), r["reading"], r["id"]))
            used.add(w)
    general = []
    for (body,) in DB.execute(
        "SELECT e.body FROM terms t JOIN entries e ON t.id=e.id WHERE t.lang='ja' AND t.kind=0 ORDER BY t.priority,t.id"
    ):
        d = json.loads(body)
        w = d["text"]
        if (
            w in used
            or not lex.get(w)
            or not d["reading"]
            or len(w) < 2
            or not re.fullmatch("[ぁ-ヺ一-龥々ー]{2,7}", w)
        ):
            continue
        if len(general) >= 8000:
            break
        used.add(w)
        general.append(
            (w, "；".join(lex[w][:2]), d["reading"], "JMdict-" + str(d["ref"]))
        )
    general.sort(key=lambda r: (len(r[2]), stable(r[0])))
    mid = len(general) // 2
    groups["middle"] = general[:mid]
    groups["advanced"] = general[mid:]
    dump("ja", groups)


def english():
    groups = {k: [] for k in ("basic", "middle", "advanced", "4", "6")}
    with (CACHE / "lexicon/en.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            w = row["word"]
            tags = row["tag"].split()
            if not re.fullmatch("[a-z]{3,16}", w) or not row["phonetic"]:
                continue
            gloss = "；".join(
                z for z in row["translation"].split("\\n")[:2] if "[" not in z
            )
            if not re.search("[一-龥]", gloss) or len(gloss) > 90 or "[" in gloss:
                continue
            rank = int(row["frq"] or 0)
            if rank <= 0:
                rank = int(row["bnc"] or 0)
            item = (
                rank if rank > 0 else 999999,
                w,
                gloss,
                "/" + row["phonetic"] + "/",
                "ECDICT",
            )
            if "cet4" in tags:
                groups["4"].append(item)
            elif "cet6" in tags:
                groups["6"].append(item)
            if rank > 0 and rank <= 30000:
                groups[
                    "basic"
                    if rank <= 1800
                    else "middle"
                    if rank <= 5000
                    else "advanced"
                ].append(item)
    for k, v in groups.items():
        v.sort(key=lambda i: (i[0], stable(i[1])))
        if k in ("4", "6"):
            v.sort(key=lambda r: abs(r[0] - (3200 if k == "4" else 6300)))
        groups[k] = [r[1:] for r in v]
    dump("en", groups)
    (OUT / "ECDICT-LICENSE.txt").write_text(
        DB.execute("select value from meta where name='license'").fetchone()[0].strip()
        + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    korean()
    japanese()
    english()
