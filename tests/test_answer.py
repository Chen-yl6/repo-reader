import json

import httpx
import pytest

from reader import answer
from reader.config import Settings
from reader.index import Hit, Index
from reader.report import guide
from reader.source import Snapshot


@pytest.fixture
def hits(monkeypatch):
    monkeypatch.setattr(answer, "_last", -100)
    monkeypatch.setattr(answer, "options", lambda: Settings("dummy"))
    monkeypatch.setattr(answer.time, "sleep", lambda t: None)
    return [Hit("a.py", 2, "password=hidden\n" + "x\n" * 1400, 1)] * 12


def test_chat(monkeypatch, hits):
    calls = []

    def post(url, **kw):
        calls.append(kw)
        if len(calls) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={"choices": [{"message": {"content": "a.py:2"}}]})

    monkeypatch.setattr(httpx, "post", post)
    assert answer.ask("where", hits) == "a.py:2"
    messages = calls[-1]["json"]["messages"]
    data = json.loads(messages[1]["content"])
    assert len(data["sources"]) == 5 and "hidden" not in str(data)
    assert len(data["sources"][0]["lines"]) <= 1800
    with pytest.raises(ValueError, match="频繁"):
        answer.ask("again", hits)


@pytest.mark.parametrize("status", [401, 503, 200, 0])
def test_errors(monkeypatch, hits, status):
    calls = []

    def post(*args, **kw):
        calls.append(kw)
        if not status:
            raise httpx.ReadTimeout("private")
        return httpx.Response(status)

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ValueError) as exc:
        answer.ask("why", hits)
    assert len(calls) == (3 if status in (0, 503) else 1)
    assert "dummy" not in str(exc.value)


def test_local(monkeypatch, hits):
    idx = Index(
        Snapshot("test", {"app.py": "def main():\n    run()", "README.md": "uv run app.py"})
    )
    assert "run" in answer.local_answer(idx, "启动", idx.search("启动"))
    assert "app.py:1" in guide(idx)
    monkeypatch.setattr(answer, "options", lambda: Settings(""))
    with pytest.raises(ValueError, match="配置"):
        answer.ask("question", hits)
