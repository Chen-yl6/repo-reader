import httpx
import pytest

from reader import answer, config
from reader.index import Hit


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in (
        "API_KEY",
        "BASE_URL",
        "MODEL",
        "TIMEOUT",
        "MAX_TOKENS",
        "THINKING",
        "RETRIES",
        "MIN_INTERVAL",
    ):
        monkeypatch.delenv("DEEPSEEK_" + k, raising=False)
    path = tmp_path / ".env"
    monkeypatch.setattr(config, "CONFIG", path)
    return path


def test_defaults(env):
    assert config.options().base_url == "https://api.deepseek.com"
    env.write_text("DEEPSEEK_BASE_URL=\n")
    assert config.options().endpoint == "https://api.deepseek.com/chat/completions"


def test_overrides(env, monkeypatch):
    env.write_text(
        "DEEPSEEK_BASE_URL=https://a.invalid/v1/\nDEEPSEEK_MODEL=one\nDEEPSEEK_API_KEY=dummy\nDEEPSEEK_TIMEOUT=15\nDEEPSEEK_MAX_TOKENS=250\nDEEPSEEK_THINKING=enabled"
    )
    assert config.options().endpoint == "https://a.invalid/v1/chat/completions"
    assert "dummy" not in repr(config.options())
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://b.invalid/v2/")
    monkeypatch.setenv("DEEPSEEK_MODEL", "two")
    monkeypatch.setattr(answer, "_last", -100)

    def post(url, **kw):
        assert url == "https://b.invalid/v2/chat/completions"
        assert kw["json"]["model"] == "two" and kw["timeout"] == 15
        assert kw["json"]["max_tokens"] == 250 and kw["json"]["thinking"]["type"] == "enabled"
        assert kw["follow_redirects"] is False
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(httpx, "post", post)
    assert answer.ask("why", [Hit("a", 1, "x", 1)]) == "ok"


@pytest.mark.parametrize(
    "value",
    [
        "BASE_URL=http://example.invalid",
        "BASE_URL=https://user@example.invalid",
        "BASE_URL=https://a.invalid/chat/completions",
        "MAX_TOKENS=huge",
        "RETRIES=15",
        "THINKING=yes",
    ],
)
def test_invalid(env, value):
    env.write_text("DEEPSEEK_" + value)
    with pytest.raises(ValueError, match="DEEPSEEK_"):
        config.options()
