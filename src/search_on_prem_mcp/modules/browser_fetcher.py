"""Page downloader backed by nodriver."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic

from search_on_prem_mcp.modules.config import Settings


@dataclass(frozen=True)
class FetchResult:
    """Rendered page content returned by the browser."""

    url: str
    final_url: str
    html: str
    elapsed_seconds: float


class BrowserFetcher:
    """Fetch rendered HTML with one short-lived nodriver browser per URL."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def fetch(self, url: str, timeout_seconds: float | None) -> FetchResult:
        """Open a URL in Chromium via nodriver and return rendered HTML."""
        effective_timeout = timeout_seconds or self._settings.default_timeout_seconds
        return await asyncio.wait_for(
            self._fetch_without_timeout(url), timeout=effective_timeout
        )

    async def _fetch_without_timeout(self, url: str) -> FetchResult:
        import nodriver as uc

        browser_args = []
        if self._settings.browser_proxy:
            browser_args.append(f"--proxy-server={self._settings.browser_proxy}")

        started_at = monotonic()
        browser = await uc.start(
            headless=self._settings.headless,
            browser_args=browser_args,
        )
        try:
            tab = await browser.get(url)
            await tab
            html = await tab.get_content()
            final_url = getattr(tab, "url", url) or url
            return FetchResult(
                url=url,
                final_url=str(final_url),
                html=html,
                elapsed_seconds=monotonic() - started_at,
            )
        finally:
            close = getattr(browser, "aclose", None)
            if close is not None:
                await close()
            else:
                browser.stop()
