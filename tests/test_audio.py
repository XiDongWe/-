from .test_api import client
from backend.starter import starter
from backend import speech


def test_clips(client):
    c = starter()
    texts = [w["ko"] for w in c["words"]] + [w["example"]["ko"] for w in c["words"]]
    texts.extend(e["ko"] for g in c["grammar"] for e in g["examples"])
    texts.extend(e["ko"] for e in c["reading"]["lines"])
    texts.append("안녕하세요.")
    texts.extend("가까나다따라마바빠사싸아자짜차카타파하아애야얘어에여예오와왜외요우워웨위유으의이국산옷달밤밥강")
    texts.extend(ch for w in c["words"] for ch in w["ko"] if "가" <= ch <= "힣")
    for t in texts:
        for male in (True, False):
            r = client.post("/api/sound", json={"text": t, "male": male})
            assert r.status_code == 200 and len(r.content) > 1000, (t, male)
    assert (
        client.post(
            "/api/sound", json={"text": "새로운 문장", "remote": True}
        ).status_code
        == 409
    )


def test_cache(client, monkeypatch, tmp_path):
    monkeypatch.setattr(speech, "path", tmp_path / "test.db")
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return speech.httpx.Response(
            200, request=speech.httpx.Request("POST", url), content=b"ID3test"
        )

    monkeypatch.setattr(speech.httpx, "post", post)
    assert (
        "my-private-token"
        not in client.put("/api/speech", json={"key": "my-private-token"}).text
    )
    for _ in range(2):
        assert (
            client.post("/api/sound", json={"text": "안녕", "remote": True}).content
            == b"ID3test"
        )
    assert len(calls) == 1
    assert not client.put("/api/speech", json={"url": "https://example.org"}).json()[
        "configured"
    ]


def test_listening(client):
    c = client.post("/api/starter").json()
    q = dict(day=c["day"], version=1, section="words", item=0, choice="错误")
    assert client.post("/api/listening", json=[q, {**q, "item": 99}]).status_code == 422
    assert (
        client.post(
            "/api/listening", json=[q, {**q, "choice": c["words"][0]["zh"]}]
        ).json()["correct"]
        == 1
    )
    assert client.get("/api/home").json()["days"][0]["attempts"] == 2
    assert client.get("/api/library").json()[0]["state"]["mistake"]["0"]["on"]
