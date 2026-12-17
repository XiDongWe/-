from datetime import datetime, timedelta, timezone
import json
import httpx
from backend import main, review
from backend.tracks import sample
from .test_api import client


def test_daily_coach_and_generation(client, monkeypatch):
    calls = []
    client.headers["X-Track"] = "en-6"

    def post(url, **kw):
        payload = kw["json"]
        scene = json.loads(payload["messages"][1]["content"])
        calls.append(scene)
        assert "planner-token" not in str(payload)
        data = (
            sample("en-6", 0)
            if "配置" in scene
            else dict(
                words=3,
                grammar=1,
                sentences=3,
                focus="grammar",
                reason="先练习造句。",
                action="听例句并替换主语。",
            )
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "usage": {"total_tokens": 101},
                "choices": [{"message": {"content": json.dumps(data)}}],
            },
        )

    monkeypatch.setattr(httpx, "post", post)
    assert client.put(
        "/api/settings",
        json=dict(
            key="planner-token",
            planning="ai",
            automatic=True,
            goal="提升口语",
            minutes=25,
            call_limit=2,
        ),
    ).is_success

    def plan():
        return client.post("/api/daily/plan", json={}).json()

    p = plan()
    assert p["coach"]["source"] == "ai" and calls[0]["goal"] == "提升口语"
    assert p["coach"]["targets"] == dict(words=3, grammar=1, sentences=3)
    assert len(p["words"]) == p["targets"]["words"] == 20
    assert plan() == p and len(calls) == 1
    assert client.post("/api/auto", json={}).json()["generated"]
    assert calls[1]["配置"]["words"] == 3
    assert calls[1]["今日训练重点"]["focus"] == "grammar"
    assert plan()["coach"] == p["coach"]
    assert client.get("/api/settings").json()["usage"]["tokens"] == 202
    assert client.get("/api/settings").json()["words"] == 20
    short = client.post("/api/daily/plan", json={"minutes": 5, "energy": "轻松"}).json()
    assert short["coach"]["estimated"] <= 5 and short["coach"]["source"] == "local"
    assert len(calls) == 2


def test_history_review_and_today_only(client, monkeypatch):
    clock = datetime(2026, 11, 11, 6, tzinfo=timezone.utc)
    monkeypatch.setattr(main, "today", lambda: clock.date().isoformat())
    monkeypatch.setattr(review, "now", lambda: clock)

    def plan(**kw):
        return client.post("/api/daily/plan", json=kw).json()

    def grade(p, k):
        return client.post(
            "/api/daily/rate",
            json=dict(day=p["day"], kind=k, rating=1, uid=p[k][0]["uid"]),
        ).json()

    p = plan()
    assert p["coach"]["source"] == "local" and p["coach"]["stats"]["completion"] is None
    grade(p, "grammar")
    clock += timedelta(days=1)
    p = plan()
    assert p["coach"]["focus"] == "grammar" and p["coach"]["reviews"] == 1
    assert p["coach"]["stats"]["completion"] == 4
    assert p["coach"]["targets"]["words"] < 20
    assert len(p["words"]) == 20
    first = grade(p, "words")
    short = plan(minutes=5, energy="轻松")
    assert short["coach"]["estimated"] <= 5
    assert short["words"][0] == first
    assert plan() == short
    assert client.get("/api/settings").json()["minutes"] == 50
    changed = client.put(
        "/api/daily/targets", json=dict(words=22, grammar=2, sentences=6)
    ).json()
    assert plan() == changed and changed["coach"]["source"] == "manual"
    clock += timedelta(days=1)
    assert plan()["coach"]["minutes"] == 50
    client.headers["X-Track"] = "ja"
    assert plan()["coach"]["stats"]["days"] == 0


def test_invalid_and_fixed(client, monkeypatch):
    calls = []

    def post(url, **kw):
        calls.append(url)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps({"words": 9000})}}]},
        )

    monkeypatch.setattr(httpx, "post", post)
    client.put("/api/settings", json=dict(key="planner-token", planning="ai"))
    for _ in range(2):
        data = client.post("/api/daily/plan", json={}).json()
        assert data["coach"]["source"] == "local"
    assert len(calls) == 1
    client.put("/api/settings", json=dict(planning="fixed", words=35))
    fixed = client.post("/api/daily/plan", json={}).json()
    assert "coach" not in fixed and len(fixed["words"]) == 35
    assert len(calls) == 1
