import json
import pytest
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from backend import db, generator
from backend.main import app
from backend.starter import starter


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    engine = create_engine(
        "sqlite:///" + (tmp_path / "test.db").as_posix(),
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(db, "engine", engine)
    db.Session.configure(bind=engine)
    with TestClient(app, headers={"x-study": "1"}) as c:
        yield c
    db.Session.configure(bind=db.engine)
    engine.dispose()


def test_workflow(client):
    c = client
    assert c.post("/api/generate", json={}).status_code == 409
    course = c.post("/api/starter").json()
    assert c.post("/api/starter").status_code == 409
    url = "/api/lessons/" + course["day"]

    def action(kind, **kw):
        return c.post(url + "/actions", json=dict(kind=kind, version=1, **kw))

    assert action("words", item=22, rating=4).status_code == 422
    assert action("words", rating=4).is_success
    assert action("grammar", rating=3, answers=[1]).is_success
    assert (
        action("reading", answers=[0, 0]).json()["state"]["reading"]["0"]["score"] == 50
    )
    assert action("time", seconds=17).is_success
    db.engine.dispose()
    db.migrate()
    assert c.get(url).json()["seconds"] == 17
    assert c.get("/api/home").json()["days"][0]["mastered"] == 1


def test_generation(client, monkeypatch):
    c = client
    token = "secret-for-test"
    assert token not in c.put("/api/settings", json={"key": token}).text
    assert token not in c.get("/api/settings").text
    replies = [{}, starter(), {}, {}, starter()["reading"]]

    def post(*args, **kwargs):
        assert kwargs["headers"]["Authorization"] == "Bearer " + token
        return generator.httpx.Response(
            200,
            request=generator.httpx.Request("POST", "https://example.org"),
            json={"choices": [{"message": {"content": json.dumps(replies.pop(0))}}]},
        )

    monkeypatch.setattr(generator.httpx, "post", post)
    first = c.post("/api/generate", json={}).json()
    assert c.post("/api/generate", json={}).json() == first
    req = {"module": "reading", "version": 1}
    assert c.post("/api/generate", json=req).status_code == 502
    assert c.get("/api/lessons/" + first["day"]).json() == first
    assert c.post("/api/generate", json=req).json()["version"] == 2
    assert (
        c.put("/api/settings", json={"url": "https://example.org"}).json()["configured"]
        is False
    )
