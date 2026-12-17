from backend.graded import syllabus
from backend.daily import KINDS, identity
from backend.tracks import TRACKS
from .test_api import client


def test_each_route_has_full_capacity_and_exam_levels_are_disjoint():
    seen = {}
    for code, (lang, route, _) in TRACKS.items():
        for kind, limit in zip(KINDS, (40, 10, 30)):
            rows = [item for k, item in syllabus(code) if k == kind]
            assert all(item["meaning"] and item["text"] for item in rows)
            ids = {identity(kind, item["text"]) for item in rows}
            assert len(ids) >= limit
            if route != "日常":
                other = seen.setdefault((lang, kind), set())
                assert not other.intersection(ids), (code, kind)
                other.update(ids)


def test_short_session_still_exposes_all_items(client):
    for code in ("ko-1", "ko-6", "ja-5", "ja-1", "en-4", "en-6"):
        client.headers["X-Track"] = code
        p = client.post("/api/daily/plan", json={"minutes": 5}).json()
        assert [len(p[k]) for k in KINDS] == [20, 2, 5]
        assert p["coach"]["estimated"] <= 5
        ids = {identity(k, item["text"]) for k, item in syllabus(code)}
        assert all(x["uid"] in ids for k in KINDS for x in p[k])
        assert client.post("/api/daily", json={}).json() == p


def test_upgrade_preserves_ratings_and_replaces_old_ungraded_items(client):
    from backend import db

    plan = client.post("/api/daily", json={}).json()
    rated = client.post(
        "/api/daily/rate",
        json=dict(kind="words", day=plan["day"], rating=3, uid=plan["words"][0]["uid"]),
    ).json()
    with db.Session() as session:
        row = session.query(db.Daily).one()
        saved = dict(row.data)
        saved.pop("syllabus")
        saved["words"] = [rated, dict(text="旧条目", uid="legacy-untouched")]
        row.data = saved
        session.commit()
    upgraded = client.post("/api/daily", json={}).json()
    assert len(upgraded["words"]) == 20
    assert upgraded["words"][0] == rated
    assert all(x["uid"] != "legacy-untouched" for x in upgraded["words"])
    assert upgraded == client.post("/api/daily", json={}).json()


def test_exhaustion_never_borrows_items(client, monkeypatch):
    from backend import daily

    client.headers["X-Track"] = "ja-1"
    limited = [(k, next(x for t, x in syllabus("ja-1") if t == k)) for k in KINDS]
    monkeypatch.setattr(daily, "syllabus", lambda code: limited)
    plan = client.post("/api/daily", json={}).json()
    assert plan["targets"]["words"] == 20
    for k, x in limited:
        assert [v["text"] for v in plan[k]] == [x["text"]]


def test_book_progress_is_scoped_and_counts_each_entry_once(client):
    client.headers["X-Track"] = "ja-5"
    url = "/api/daily/progress/words"
    initial = client.get(url).json()
    assert initial["learned"] == 0 and initial["total"] >= 40
    assert len(set(initial["alternatives"])) >= 4
    plan = client.post("/api/daily", json={}).json()
    for rating in (2, 3):
        assert client.post(
            "/api/daily/rate",
            json=dict(
                kind="words",
                day=plan["day"],
                rating=rating,
                uid=plan["words"][0]["uid"],
            ),
        ).is_success
    assert client.get(url).json()["learned"] == 1
    assert client.get("/api/daily/progress/grammar").json()["learned"] == 0
    client.headers["X-Track"] = "ja-4"
    assert client.get(url).json()["learned"] == 0
