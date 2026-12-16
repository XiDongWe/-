from datetime import datetime, timezone, timedelta
import json
import httpx
from backend import main, review
from backend.links import select_links, linked
from backend.models import Course
from backend.tracks import sample
from .test_api import client


def test_review_candidates():
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)

    def row(word, offset, grade):
        return dict(
            text=word,
            review=dict(
                rating=grade,
                due=(now + timedelta(minutes=offset)).isoformat(),
                interval=1440,
            ),
        )

    words = [
        row("already strong", 300, 4),
        row("new miss", 10, 1),
        row("due", 0, 3),
        row("weak", -30, 2),
    ]
    assert select_links(dict(words={x["text"]: x for x in words}, grammar={}), now)[
        "words"
    ] == ["weak", "due", "new miss"]
    c = Course.model_validate(sample("en-6", 0))
    assert not linked(c, dict(words=["biases", "view"]), "en")
    assert linked(c, dict(words=["BIAS"]), "en")
    assert not linked(c, dict(grammar=["missing pattern"]), "en")


def test_course_retries_with_review_words(client, monkeypatch):
    clock = datetime(2026, 12, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(main, "today", lambda: clock.date().isoformat())
    monkeypatch.setattr(main, "now", lambda: clock)
    monkeypatch.setattr(review, "now", lambda: clock)
    client.headers["X-Track"] = "en-6"
    client.put(
        "/api/settings", json=dict(key="mock-key", words=3, grammar=1, sentences=3)
    )
    plan = client.post("/api/daily", json={}).json()
    focus = {}
    for kind in ["words", "grammar"]:
        x = plan[kind][0]
        focus[kind] = x["text"]
        assert client.post(
            "/api/daily/rate",
            json=dict(day=plan["day"], uid=x["uid"], kind=kind, rating=1),
        ).is_success
    clock += timedelta(days=1)
    requests = []

    def reply(url, **kw):
        context = json.loads(kw["json"]["messages"][1]["content"])
        requests.append(context)
        assert context["复习材料"] == {k: [v] for k, v in focus.items()}
        data = sample("en-6", 1)
        if len(requests) == 2:
            data["reading"]["lines"][0]["analysis"] += " " + focus["grammar"]
            data["reading"]["lines"][0]["ko"] += " " + focus["words"] + "."
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(data)}}]},
        )

    monkeypatch.setattr(httpx, "post", reply)
    res = client.post("/api/generate", json={})
    assert res.is_success, res.text
    assert len(requests) == 2
    assert focus["words"] not in [v["ko"] for v in res.json()["words"]]
    assert client.get("/api/daily/due").json()["words"][0]["text"] == focus["words"]
