from __future__ import annotations

from search_on_prem_mcp.modules.config import load_settings


def test_load_settings_reads_lowercase_proxy_env(monkeypatch) -> None:
    monkeypatch.setenv("http_proxy", "http://proxy.local:8000")
    monkeypatch.setenv("https_proxy", "http://secure-proxy.local:8000")
    monkeypatch.setenv("SEARCH_DEFAULT_TIMEOUT_SECONDS", "12.5")
    monkeypatch.setenv("SEARCH_MAX_CONCURRENCY", "7")

    settings = load_settings()

    assert settings.http_proxy == "http://proxy.local:8000"
    assert settings.https_proxy == "http://secure-proxy.local:8000"
    assert settings.browser_proxy == "http://secure-proxy.local:8000"
    assert settings.default_timeout_seconds == 12.5
    assert settings.max_concurrency == 7
