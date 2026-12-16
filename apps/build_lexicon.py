"""Build the Windows-only offline dictionary from pinned, verified snapshots."""

import csv, json, sqlite3, hashlib, os, re, zipfile, unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import httpx

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / ".temp/lexicon"
BASE = "https://raw.githubusercontent.com/"
EN = BASE + "skywind3000/ECDICT/39cfb9672c0906b63569e0453c2e6abfb9ab182a/"
KR = (
    BASE
    + "spellcheck-ko/korean-dict-nikl/42c0d01889f34536e9cf94fe57f62bd2055b1bde/krdict/"
)
JP = "https://github.com/scriptin/jmdict-simplified/releases/download/3.6.2%2B20261215195728/jmdict-eng-3.6.2%2B20261215195728.json.zip"
SOURCES = {
    "en.csv": EN + "ecdict.csv",
    "en-license.txt": EN + "LICENSE",
    "ja.zip": JP,
    **{f"{i:03}.xml": KR + f"{i:03}.xml" for i in range(1, 12)},
}
CHECKS = json.loads((ROOT / "apps/lexicon_hashes.json").read_text())


def fetch(name):
    path = D / name

    def valid(data):
        return hashlib.sha256(data).hexdigest() == CHECKS[name]

    if path.is_file() and valid(path.read_bytes()):
        return
    r = httpx.get(SOURCES[name], follow_redirects=True, timeout=180)
    r.raise_for_status()
    if not valid(r.content):
        raise ValueError(name)
    path.write_bytes(r.content)


KANA = str.maketrans({i: i - 96 for i in range(12449, 12535)})


def norm(s):
    return " ".join(
        unicodedata.normalize("NFKC", s).casefold().replace("’", "'").split()
    ).translate(KANA)


def add(db, lang, word, reading, senses, aliases, zh, priority=1, **extra):
    if not word or not senses:
        return
    info = dict(text=word, reading=reading, senses=senses, **extra)
    uid = db.execute(
        "INSERT INTO entries(lang,body) VALUES(?,?)",
        (lang, json.dumps(info, ensure_ascii=False, separators=(",", ":"))),
    ).lastrowid
    keys = {norm(x): 3 for x in zh if 0 < len(x) <= 28}
    keys.update({norm(x): 2 for x in aliases if x})
    if reading and lang != "en":
        keys[norm(reading.replace("ː", ""))] = 1
    keys[norm(word)] = 0
    db.executemany(
        "INSERT INTO terms VALUES(?,?,?,?,?)",
        [(lang, k, t, priority, uid) for k, t in keys.items() if k],
    )


def english(db):
    with (D / "en.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            word = row["word"].strip()
            senses = (
                (row["translation"] or row["definition"])
                .replace("\\n", "\n")
                .splitlines()
            )
            forms = []
            for pair in row["exchange"].split("/"):
                k, _, value = pair.partition(":")
                if k in ("p", "d", "i", "3", "s", "r", "t") and value != word:
                    forms.append(value)
            reverse = []
            for sense in senses:
                for t in re.split("[;；,，、]", sense):
                    t = re.sub(r"^[a-z. /]+\. *", "", t.strip())
                    if re.fullmatch("[一-鿿]{1,20}", t):
                        reverse.append(t)
            add(
                db,
                "en",
                word,
                row["phonetic"],
                senses,
                forms,
                reverse,
                0 if row["oxford"] == "1" or row["collins"] else 1,
                forms=list(dict.fromkeys(forms))[:8],
            )


def japanese(db):
    with zipfile.ZipFile(D / "ja.zip") as z, z.open(z.namelist()[0]) as f:
        for line in f:
            if not line.startswith(b'{"id":'):
                continue
            x = json.loads(line.rstrip(b", ]\r\n"))
            for r in x["kana"]:
                spellings = [
                    w
                    for w in x["kanji"]
                    if "*" in r["appliesToKanji"] or w["text"] in r["appliesToKanji"]
                ]
                for w in spellings or [r]:
                    senses = []
                    for s in x["sense"]:
                        if not (
                            "*" in s["appliesToKanji"]
                            or w["text"] in s["appliesToKanji"]
                        ):
                            continue
                        if not (
                            "*" in s["appliesToKana"] or r["text"] in s["appliesToKana"]
                        ):
                            continue
                        labels = (
                            s["partOfSpeech"] + s["field"] + s["misc"] + s["dialect"]
                        )
                        gloss = "; ".join(g["text"] for g in s["gloss"])
                        senses.append(
                            "[" + ", ".join(labels) + "] " + gloss if labels else gloss
                        )
                    add(
                        db,
                        "ja",
                        w["text"],
                        r["text"],
                        senses,
                        [],
                        [],
                        0 if w["common"] or r["common"] else 1,
                        ref=x["id"],
                    )


def fields(x):
    return {a.get("att"): a.get("val", "") for a in x.findall("feat")}


def korean(db):
    for file in sorted(D.glob("[0-9][0-9][0-9].xml")):
        if file.name not in SOURCES:
            continue
        # Export includes stray XML-forbidden controls in translation fields.
        import io

        xml = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", file.read_bytes())
        for _, x in ET.iterparse(io.BytesIO(xml)):
            if x.tag != "LexicalEntry":
                continue
            meta = fields(x)
            word = fields(x.find("Lemma")).get("writtenForm", "")
            forms = [fields(t) for t in x.findall("WordForm")]
            reading = next(
                (t.get("pronunciation", "") for t in forms if t.get("type") == "발음"),
                "",
            )
            variants = [t["writtenForm"] for t in forms if t.get("writtenForm")]
            senses = []
            reverse = []
            for s in x.findall("Sense"):
                zh = next(
                    (
                        fields(t)
                        for t in s.findall("Equivalent")
                        if fields(t).get("language") == "중국어"
                    ),
                    {},
                )
                lemma = zh.get("lemma", "")
                reverse.extend(re.split("[，、；,;]", lemma))
                example = next(
                    (
                        fields(t).get("example", "")
                        for t in s.findall("SenseExample")
                        if fields(t).get("type") == "문장"
                    ),
                    "",
                )
                senses.append(
                    dict(
                        title=lemma,
                        definition=zh.get("definition", ""),
                        original=fields(s).get("definition", ""),
                        example=example,
                    )
                )
            add(
                db,
                "ko",
                word,
                reading,
                senses,
                variants,
                reverse,
                {"초급": 0, "중급": 1, "고급": 2}.get(meta.get("vocabularyLevel"), 3),
                ref=x.get("val"),
                pos=meta.get("partOfSpeech", ""),
                origin=meta.get("origin", ""),
                forms=variants,
            )
            x.clear()


def build():
    D.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, SOURCES))
    path = D / "new.sqlite"
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
    PRAGMA journal_mode=OFF;
    PRAGMA synchronous=OFF;
    PRAGMA cache_size=-128000;
    CREATE TABLE entries(id INTEGER PRIMARY KEY,lang TEXT,body TEXT);
    CREATE TABLE terms(lang TEXT,key TEXT,kind INTEGER,priority INTEGER,id INTEGER);
    CREATE TABLE meta(name TEXT PRIMARY KEY,value TEXT);
    """)
    for lang, func in [("en", english), ("ja", japanese), ("ko", korean)]:
        func(db)
        n = db.execute("select count(*) from entries where lang=?", (lang,)).fetchone()[
            0
        ]
        print(lang, n, flush=True)
        if n < {"en": 500000, "ja": 180000, "ko": 50000}[lang]:
            raise ValueError(lang)
        db.execute("insert into meta values(?,?)", (lang, str(n)))
    db.execute(
        "insert into meta values(?,?)",
        ("license", (D / "en-license.txt").read_text(encoding="utf8")),
    )
    db.execute("CREATE INDEX lookup ON terms(lang,key,kind,priority,id)")
    db.commit()
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("index")
    db.close()
    out = ROOT / "release/lexicon.sqlite"
    out.parent.mkdir(exist_ok=True)
    os.replace(path, out)
    print(out.stat().st_size)


if __name__ == "__main__":
    build()
