import copy
import json
from .test_api import client
from backend import pairing
from backend.db import Session
from backend.tracks import sample


def exchange(request):
    with Session() as s:
        result = pairing.merge(s, json.loads(json.dumps(request)))
        s.commit()
        return json.loads(json.dumps(result))


def test_offline_merge_and_replay(client):
    client.put("/api/settings", json={"key": "never-transfer", "planning": "local"})
    course = client.post("/api/starter", json={}).json()
    p = client.post("/api/daily/plan", json={}).json()
    first = exchange({"routes": {}})
    assert "never-transfer" not in json.dumps(first)
    assert "settings" not in first
    assert first["daily"] == first["courses"] == 1
    record = first["routes"]["ko"]
    phone = record["plans"][0]
    assert phone["words"][0]["uid"].startswith("words|")
    item = phone["words"][0]
    item.update(
        done=True,
        review={
            "rating": 3,
            "reviews": 1,
            "due": "2027-01-01T00:00:00.000Z",
            "interval": 4320,
            "ease": 2.5,
            "streak": 1,
        },
    )
    lesson = record["courses"][0]
    lesson["state"]["words"]["0"] = item["review"]
    lesson["seconds"] = 35
    lesson["correct"] = lesson["attempts"] = 1
    record["cards"].append(
        {
            "word": "달빛",
            "meaning": "月光",
            "custom": True,
            "source": "导入词汇",
            "reading": "",
        }
    )
    assert client.post(
        "/api/daily/rate",
        json=dict(day=p["day"], kind="grammar", uid=p["grammar"][0]["uid"], rating=4),
    ).is_success
    combined = exchange(first)
    assert combined == exchange(combined)
    after = client.post("/api/daily", json={}).json()
    assert after["words"][0]["done"] and after["grammar"][0]["done"]
    assert after["words"][0]["uid"] == p["words"][0]["uid"]
    assert client.get("/api/lessons/" + course["day"]).json()["seconds"] == 35
    assert client.get("/api/home").json()["days"][0]["correct"] == 1
    assert any(row["word"] == "달빛" for row in client.get("/api/cards").json())
    conflict = copy.deepcopy(combined)
    conflict["routes"]["ko"]["courses"][0].update(sample("ko", 1))
    result = exchange(conflict)
    assert result["conflicts"] == 1 and not result["routes"]["ko"]["courses"]
    assert (
        client.get("/api/lessons/" + course["day"]).json()["topic"] == course["topic"]
    )


def test_pair_scope(client):
    assert pairing.private("192.168.1.10")
    assert not pairing.private("203.0.113.1")
    assert not client.post("/api/pair/stop", json={}).json()["active"]
    assert (
        client.post(
            "/api/pair/start", json={}, headers={"Host": "untrusted.invalid"}
        ).status_code
        == 403
    )
    assert client.get("/api/pair/start").status_code in (404, 405)
