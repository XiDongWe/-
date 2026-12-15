from hashlib import sha256
from .test_api import client
from backend import db
from backend.tracks import TRACKS


def test_packs(client):
    for code in TRACKS:
        rows = client.get("/api/cards", headers={"X-Track": code}).json()
        assert len(rows) == (33 if code == "ko" else 16)
        assert sum(c["source"] == "扩展词汇" for c in rows) == 10
        for c in rows:
            assert c["meaning"] and not c["review"]
            for voice in ("", "male"):
                file = (
                    db.ROOT
                    / "backend/audio"
                    / voice
                    / (sha256(c["word"].encode()).hexdigest() + ".mp3")
                )
                assert file.stat().st_size > 900, (code, c["word"])


def test_import(client):
    client.headers["X-Track"] = "en-4"
    text = '\ufeffword,meaning,reading\r\nCloud,"云,云朵",/klaʊd/\nCLOUD,重复\nbenefit,已存在'

    def batch(text, save=False):
        return client.post("/api/cards/import", json={"text": text, "save": save})

    def deck():
        return client.get("/api/cards").json()

    assert batch(text).json()["skipped"] == 2
    assert len(deck()) == 16
    assert batch(text + "\nmissing", True).status_code == 422
    assert batch('word,"unterminated', True).status_code == 422
    assert (
        batch("x,y\n" + "\n".join(f"word{i},词" for i in range(1000)), True).status_code
        == 422
    )
    assert len(deck()) == 16
    assert batch(text, True).is_success
    assert deck()[-1]["meaning"] == "云,云朵"
    assert batch("cloud,覆盖", True).status_code == 422
    assert batch("星空\t夜空\tほしぞら", True).is_success

    def rate(word, n):
        return client.post("/api/cards/rate", json={"word": word, "rating": n})

    assert rate("cloud", 1).json()["interval"] == 10
    assert rate("cloud", 4).json()["reviews"] == 2
    assert rate("benefit", 3).is_success
    assert rate("benefit", 5).status_code == 422
    assert next(c for c in deck() if c["word"] == "Cloud")["review"]["rating"] == 4
    assert len(deck()) == 18
    assert client.get("/api/library").json() == []
    client.headers["X-Track"] = "en-6"
    assert len(deck()) == 16
    assert rate("cloud", 1).status_code == 404

    def remove(word):
        return client.post("/api/cards/remove", json={"word": word})

    assert remove("Cloud").status_code == 404
    client.headers["X-Track"] = "en-4"
    assert remove("benefit").status_code == 404
    assert remove("Cloud").is_success
    assert len(deck()) == 17 and rate("Cloud", 1).status_code == 404
