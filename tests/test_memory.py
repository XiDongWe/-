import json
import subprocess
from datetime import datetime, timedelta, timezone
import httpx
from backend import main, review
from .test_api import client


def test_memory_lifecycle(monkeypatch):
    clock = datetime(2026, 12, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(review, "now", lambda: clock)
    card = review.schedule({}, 3)
    assert card["interval"] == 2880
    for _ in range(3):
        clock += timedelta(minutes=card["interval"])
        before = card
        card = review.schedule(card, 3)
        assert card["stability"] > before["stability"]
    clock += timedelta(minutes=card["interval"])
    lost = review.schedule(card, 1)
    assert (
        lost["lapses"] == 1
        and lost["interval"] == 10
        and lost["stability"] < card["stability"]
    )
    clock += timedelta(minutes=10)
    found = review.schedule(lost, 4)
    assert found["interval"] == 1440 and found["first"] == 1
    assert review.schedule(found, 4)["interval"] == 1440
    clock += timedelta(days=1)
    assert review.schedule(found, 3)["first"] == 3


def test_android_desktop_parity(monkeypatch):
    clock = datetime(2026, 12, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(review, "now", lambda: clock)
    old = dict(reviews=3, rating=3, due="2026-12-01T00:00:00.000Z", interval=4320)
    vectors = []
    for start in [old, {}]:
        card = start
        for delta, rating in [
            (0, 3),
            (2880, 2),
            (10080, 1),
            (10, 4),
            (2, 4),
            (1440, 3),
            (43200, 4),
            (144000, 1),
        ]:
            clock += timedelta(minutes=delta)
            vectors.append([card, rating, int(clock.timestamp() * 1000)])
            card = review.schedule(card, rating)
    js = """import {schedule} from './frontend/src/memory.ts';
    import {readFileSync} from 'node:fs';
    console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(v=>schedule(...v))));"""
    data = json.loads(
        subprocess.check_output(
            ["node", "--experimental-strip-types", "--input-type=module", "-e", js],
            input=json.dumps(vectors).encode(),
        )
    )
    for (old, rating, at), actual in zip(vectors, data):
        clock = datetime.fromtimestamp(at / 1000, timezone.utc)
        expected = review.schedule(old, rating)
        for key in ("due", "last"):
            assert datetime.fromisoformat(actual.pop(key)) == datetime.fromisoformat(
                expected.pop(key)
            )
        assert actual == expected


def test_weekly_coaching(client, monkeypatch):
    clock = datetime(2026, 12, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(main, "today", lambda: clock.date().isoformat())
    monkeypatch.setattr(review, "now", lambda: clock)
    calls = []

    def model(url, **kw):
        scene = json.loads(kw["json"]["messages"][1]["content"])
        calls.append(scene)
        result = dict(
            words=2,
            grammar=1,
            sentences=1,
            focus="grammar",
            reason="练习语法",
            action="替换主语造句",
        )
        if scene["need_weekly"]:
            result["weekly"] = "重点练习语法，第七天不看提示造句。"
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(result)}}]},
        )

    monkeypatch.setattr(httpx, "post", model)
    client.put("/api/settings", json=dict(key="fake-test-token", planning="ai"))

    def plan():
        return client.post("/api/daily/plan", json={}).json()

    p = plan()
    assert not calls[0]["need_weekly"]

    def rate(n, due):
        return client.post(
            "/api/daily/rate",
            json=dict(
                day=main.today(),
                kind="grammar",
                rating=n,
                uid=p["grammar"][0]["uid"],
                due_only=due,
            ),
        ).json()

    rate(1, False)
    clock += timedelta(days=1)
    report = plan()["coach"]["weekly"]
    assert report["day"] == main.today() and calls[-1]["need_weekly"]
    rate(1, True)
    clock += timedelta(minutes=10)
    assert rate(3, True)["review"]["first"] == 1
    clock += timedelta(days=1)
    assert plan()["coach"]["weekly"] == report and not calls[-1]["need_weekly"]
    assert calls[-1]["recent"]["recall"]["grammar"] == dict(total=1, clear=0)
    clock += timedelta(days=6)
    assert plan()["coach"]["weekly"]["day"] == main.today()
    assert len(calls) == 4 and calls[-1]["need_weekly"]
