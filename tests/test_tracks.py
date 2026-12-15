from .test_api import client
import os
from datetime import timedelta
import hashlib
from backend import db, review, generator
from backend.tracks import TRACKS, sample
from backend.models import Settings
import pytest, json


def test_profiles(client):
    routes = client.get("/api/tracks").json()
    assert routes["active"] == "ko"
    client.put("/api/settings", json=dict(words=12))
    assert (
        client.get("/api/settings", headers={"X-Track": "en-4"}).json()["words"] == 20
    )
    assert len(routes["options"]) == 22
    for code in TRACKS:
        client.headers["X-Track"] = code
        assert not client.get("/api/home").json()["days"]
        assert client.put("/api/tracks/" + code, json={}).is_success
        assert client.get("/api/tracks").json()["active"] == code
        result = client.post("/api/starter").json()
        assert result["words"] == sample(code)["words"]
        assert len(client.get("/api/library").json()) == 1
        for w in result["words"]:
            for text in [w["ko"], w["example"]["ko"]]:
                for folder in ("", "male"):
                    assert (
                        db.ROOT
                        / "backend/audio"
                        / folder
                        / (hashlib.sha256(text.encode()).hexdigest() + ".mp3")
                    ).stat().st_size > 900
    assert client.get("/api/home", headers={"X-Track": "bad"}).status_code == 422
    assert client.get("/api/tracks").json()["active"] == "en-6"


def test_review(client, monkeypatch):
    clock = review.now()
    monkeypatch.setattr(review, "now", lambda: clock)
    from backend import main

    monkeypatch.setattr(main, "now", lambda: clock)
    c = client.post("/api/starter").json()
    url = "/api/lessons/" + c["day"] + "/actions"

    def act(**kw):
        return client.post(url, json={"version": 1, **kw}).json()

    v = act(kind="dictation", typed="약쏙")["state"]
    assert v["mistake"]["0"]["on"] and v["words"]["0"]["interval"] == 10
    assert not client.get("/api/home").json()["due"]
    clock += timedelta(minutes=11)
    assert len(client.get("/api/home").json()["due"]) == 1
    assert not client.get("/api/home", headers={"X-Track": "ja-1"}).json()["due"]
    assert act(kind="words", rating=4)["state"]["words"]["0"]["interval"] == 7 * 1440
    assert not client.get("/api/home").json()["due"]
    act(kind="sentence", typed=c["reading"]["lines"][0]["ko"])
    assert client.get("/api/home").json()["writing"] == [1, 2]


def test_target_prompt(client, monkeypatch):
    client.headers["X-Track"] = "en-6"
    token = "not-a-live-key"
    client.put("/api/settings", json=dict(key=token, words=3, grammar=1))
    assert (
        client.get("/api/settings", headers={"X-Track": "ja-1"}).json()["words"] == 20
    )
    if os.name == "nt":
        with db.Session() as s:
            assert token not in s.get(db.Profile, 1).secret
    sent = []

    def post(url, **kw):
        sent.append(str(kw["json"]))
        body = sample("ko-1" if len(sent) == 1 else "en-6")
        return generator.httpx.Response(
            200,
            request=generator.httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(body)}}]},
        )

    monkeypatch.setattr(generator.httpx, "post", post)
    r = client.post("/api/generate", json={})
    assert r.json()["words"][0]["ko"] == "qualitative" and len(sent) == 2
    assert "CET 六级" in sent[0] and "韩国标准语" not in sent[0]
    with pytest.raises(ValueError):
        Settings(url="http://example.org")


def test_upgrade(client, tmp_path, monkeypatch):
    import sqlite3
    from contextlib import closing

    monkeypatch.setattr(db, "path", tmp_path / "test.db")
    lesson = client.post("/api/starter").json()
    with db.engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE preferences")
        conn.exec_driver_sql("DELETE FROM language_profiles WHERE id != 1")
        conn.exec_driver_sql("PRAGMA user_version=2")
    db.migrate()
    db.migrate()
    (backup,) = (tmp_path / "backups").glob("*.sqlite")
    with closing(sqlite3.connect(backup)) as original:
        assert original.execute("PRAGMA user_version").fetchone() == (2,)
        assert original.execute("SELECT COUNT(*) FROM daily_lessons").fetchone() == (1,)
    assert client.get("/api/library").json()[0]["words"] == lesson["words"]
    assert client.get("/api/library", headers={"X-Track": "en-6"}).json() == []
