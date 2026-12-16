import httpx, json, pytest
from backend import lexicon
from .test_api import client


def test_missing_index_and_bad_query(client, monkeypatch, tmp_path):
    monkeypatch.setattr(lexicon, "DB", tmp_path / "missing.sqlite")
    assert client.get("/api/lexicon", params={"q": "학교"}).json()["available"] is False
    assert not lexicon.DB.exists()
    assert client.get("/api/lexicon", params={"q": "x" * 101}).status_code == 422
    lexicon.DB.write_bytes(b"bad file")
    assert not lexicon.lookup("ko", "학교")["available"]


@pytest.mark.skipif(not lexicon.DB.is_file(), reason="requires Windows index")
def test_offline_lexicon(client):
    def query(code, q):
        return client.get(
            "/api/lexicon", headers={"X-Track": code}, params={"q": q}
        ).json()["entries"]

    assert any("学校" in x["meaning"] for x in query("ko", "학교"))
    assert any(x["text"] == "학교" for x in query("ko", "学校"))
    assert any(x["text"] == "학교" for x in query("ko", "학교에서"))
    assert any(x["text"] == "먹다" for x in query("ko", "먹었어요"))
    assert len(query("ko", "눈")) >= 2
    for phrase, lemma in (
        ("샀어요", "사다"),
        ("들었어요", "듣다"),
        ("추웠어요", "춥다"),
        ("안녕하세요", "안녕하다"),
    ):
        assert any(x["text"] == lemma for x in query("ko", phrase))
    assert query("en", "学校")[0]["text"] == "school"
    assert any(x["text"] == "学校" for x in query("ja", "ガッコウ"))
    assert any(
        x["text"] == "食べる" and x["match"] == "推测原形"
        for x in query("ja", "食べました")
    )
    assert any(
        x["text"] == "go" and x["match"] == "词典活用形" for x in query("en-6", "went")
    )
    assert "学校" in query("en", "SCHOOL")[0]["meaning"]
    assert not query("en", "schoolxxxx")
    assert client.get("/api/settings").json()["usage"]["calls"] == 0


def test_context_cache(client, monkeypatch):
    calls = []

    def reply(url, **kw):
        calls.append(kw["json"]["messages"][-1]["content"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "示例讲解"}}]},
        )

    monkeypatch.setattr(httpx, "post", reply)
    client.put("/api/settings", json={"key": "example-test-key"})

    def ask(ctx):
        return client.post(
            "/api/explain", json=dict(kind="words", text="눈", context=ctx)
        ).json()["cached"]

    assert not ask("눈이 와요.") and ask("눈이 와요.")
    assert not ask("눈을 감아요.") and not ask(None)
    assert len(calls) == 3 and "눈을 감아요." in calls[1]
