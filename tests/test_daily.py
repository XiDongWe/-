from .test_api import client
from backend import main
from backend.kana import ruby
from backend.daily import KINDS


def test_kana(client):
    text = "学校に行きます。今日は食べる。"
    parts = client.post("/api/kana", json={"rows": [[text, ""]]}).json()[0]
    assert "".join(p[0] for p in parts) == text
    assert ["学校", "がっこう"] in parts and ["行", "い"] in parts
    assert ruby("見直し", "みなおし") == [
        ["見", "み"],
        ["直", "なお"],
        ["し", ""],
    ] or ruby("見直し", "みなおし") == [["見直", "みなお"], ["し", ""]]
    assert ruby("学校", "ガッコウ") == [["学校", "がっこう"]]
    assert ruby("バス停", "バステイ") == [["バス", ""], ["停", "てい"]]
    assert ruby("休館")[0] == ["休館", "きゅうかん"]


def test_daily(client, monkeypatch):
    client.headers["X-Track"] = "ja-1"
    day = "2026-10-01"
    monkeypatch.setattr(main, "today", lambda: day)

    def today():
        return client.post("/api/daily", json={}).json()

    def change(w, g, n):
        return client.put(
            "/api/daily/targets", json=dict(words=w, grammar=g, sentences=n)
        )

    assert change(41, 3, 8).status_code == 422
    first = change(30, 3, 8).json()
    assert first == today()
    assert [len(first[k]) for k in KINDS] == [30, 3, 8]
    for k in KINDS:
        v = dict(day=day, kind=k, uid=first[k][-1]["uid"], rating=3)
        assert client.post("/api/daily/rate", json=v).json()["review"]["reviews"] == 1
        assert client.post("/api/daily/rate", json=v).json()["review"]["reviews"] == 2
    small = change(1, 1, 1).json()
    assert all(small[k][0]["done"] for k in KINDS)
    first = change(30, 3, 8).json()
    day = "2026-10-02"
    second = today()
    for k in KINDS:
        assert not {x["uid"] for x in second[k]}.intersection(
            x["uid"] for x in first[k]
        )
    assert client.post("/api/daily/rate", json=v).status_code == 409
    assert client.get("/api/daily/history").json() == [second, first]
    client.headers["X-Track"] = "en-4"
    assert not client.get("/api/daily/history").json()
    assert len(today()["words"]) == 20
    assert change(40, 10, 30).is_success
    assert len(today()["sentences"]) == 30
