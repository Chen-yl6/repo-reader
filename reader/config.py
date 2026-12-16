"""Read connection settings only from the process and RepoReader's own .env."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

CONFIG = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    timeout: int = 35
    max_tokens: int = 1200
    thinking: str = "disabled"
    retries: int = 2
    min_interval: int = 2

    @property
    def endpoint(self):
        return self.base_url + "/chat/completions"


def options():
    values = dotenv_values(CONFIG, encoding="utf-8-sig", interpolate=False)

    def get(name, default=""):
        key = "DEEPSEEK_" + name
        return (os.getenv(key) or "").strip() or (values.get(key) or "").strip() or default

    def number(name, default, low, high):
        try:
            value = int(get(name, default))
            if low <= value <= high:
                return value
        except ValueError:
            pass
        raise ValueError(f"DEEPSEEK_{name} 应为 {low} 到 {high} 之间的整数")

    base = get("BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    try:
        url = urlsplit(base)
        invalid = (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
            or url.port == 0
            or any(c.isspace() for c in base)
            or "\\" in base
            or url.path.endswith("/chat/completions")
        )
    except ValueError:
        invalid = True
    if invalid:
        raise ValueError(
            "DEEPSEEK_BASE_URL 应为 HTTPS 基础地址，不含凭据、查询参数或 chat/completions"
        )
    thinking = get("THINKING", Settings.thinking)
    if thinking not in ("enabled", "disabled"):
        raise ValueError("DEEPSEEK_THINKING 应为 enabled 或 disabled")
    return Settings(
        api_key=get("API_KEY"),
        base_url=base,
        model=get("MODEL", DEFAULT_MODEL),
        timeout=number("TIMEOUT", Settings.timeout, 3, 90),
        max_tokens=number("MAX_TOKENS", Settings.max_tokens, 128, 3000),
        thinking=thinking,
        retries=number("RETRIES", Settings.retries, 0, 3),
        min_interval=number("MIN_INTERVAL", Settings.min_interval, 1, 60),
    )
