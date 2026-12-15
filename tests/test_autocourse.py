import json
import httpx
from .test_api import client
from backend import main
from backend.tracks import sample


def test_auto_limit_cache_and_daily(client, monkeypatch):
    calls = []
    day = "2026-12-15"
    monkeypatch.setattr(main, "today", lambda: day)

    def reply(url, **kw):
        data = kw["json"]
        calls.append(data)
        text = (
            "这里是中文讲解。"
            if "max_tokens" in data
            else json.dumps(sample("en-6", 0))
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "usage": {"total_tokens": 234},
                "choices": [{"message": {"content": text}}],
            },
        )

    monkeypatch.setattr(httpx, "post", reply)
    assert client.post("/api/auto", json={}).json() == {"generated": False}
    client.headers["X-Track"] = "en-6"
    cfg = dict(
        key="fake-token-only",
        automatic=True,
        call_limit=2,
        words=3,
        grammar=1,
        sentences=3,
    )
    assert client.put("/api/settings", json=cfg).is_success
    assert client.post("/api/auto", json={}).json() == {"generated": True}
    assert not client.post("/api/auto", json={}).json()["generated"]
    assert (
        client.post("/api/daily", json={}).json()["words"][0]["text"] == "qualitative"
    )
    q = {"text": "qualitative", "kind": "words"}
    assert not client.post("/api/explain", json=q).json()["cached"]
    assert client.post("/api/explain", json=q).json()["cached"]
    assert len(calls) == 2 and "fake-token-only" not in str(calls)
    client.headers["X-Track"] = "ja"
    settings = client.get("/api/settings").json()
    assert not settings["automatic"] and settings["call_limit"] == 2
    assert settings["usage"]["tokens"] == 468
    assert client.post("/api/explain", json=q).status_code == 429
    day = "2026-12-16"
    assert not client.post("/api/explain", json=q).json()["cached"]
    assert len(calls) == 3


def test_failed_auto_stays_offline(client, monkeypatch):
    def fail(url, **kw):
        raise httpx.ConnectTimeout("test")

    monkeypatch.setattr(httpx, "post", fail)
    assert client.put(
        "/api/settings", json=dict(key="fake-token", automatic=True, call_limit=1)
    ).is_success
    offline = client.post("/api/daily", json={}).json()
    assert client.post("/api/auto", json={}).status_code == 502
    assert not client.post("/api/auto", json={}).json()["generated"]
    assert client.post("/api/generate", json={}).status_code == 429
    assert client.get("/api/settings").json()["usage"]["calls"] == 1
    assert client.post("/api/daily", json={}).json() == offline


def test_local_bank(client):
    for lang in ("ko", "ja", "en"):
        client.headers["X-Track"] = lang
        for kind, minimum in (("words", 5000), ("grammar", 40), ("sentences", 3000)):
            data = client.get("/api/bank/" + kind).json()
            assert len({i["uid"] for i in data}) == len(data) >= minimum
            assert all(i["text"].strip() and i["meaning"].strip() for i in data)
            assert not any(i.get("generated") for i in data)
    assert client.get("/api/settings").json()["usage"]["calls"] == 0
