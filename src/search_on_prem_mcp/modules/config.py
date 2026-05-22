"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from dataclasses import dataclass
from os import getenv


@dataclass(frozen=True)
class Settings:
    """Configuration shared by tools and browser fetches."""

    default_timeout_seconds: float = 30.0
    max_concurrency: int = 4
    headless: bool = True
    http_proxy: str | None = None
    https_proxy: str | None = None

    @property
    def browser_proxy(self) -> str | None:
        """Proxy passed to Chromium; HTTPS proxy wins when both are present."""
        return self.https_proxy or self.http_proxy


def _get_float(name: str, default: float) -> float:
    raw_value = getenv(name)
    if not raw_value:
        return default
    return float(raw_value)


def _get_int(name: str, default: int) -> int:
    raw_value = getenv(name)
    if not raw_value:
        return default
    return int(raw_value)


def _get_bool(name: str, default: bool) -> bool:
    raw_value = getenv(name)
    if raw_value is None:
        return default
    return raw_value.lower() in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    """Load settings from env, including lowercase/uppercase proxy vars."""
    return Settings(
        default_timeout_seconds=_get_float("SEARCH_DEFAULT_TIMEOUT_SECONDS", 30.0),
        max_concurrency=_get_int("SEARCH_MAX_CONCURRENCY", 4),
        headless=_get_bool("SEARCH_HEADLESS", True),
        http_proxy=getenv("http_proxy") or getenv("HTTP_PROXY"),
        https_proxy=getenv("https_proxy") or getenv("HTTPS_PROXY"),
    )
