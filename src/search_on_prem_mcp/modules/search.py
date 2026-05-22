"""Search and scraping orchestration."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from urllib.parse import quote_plus, urlparse

from search_on_prem_mcp.modules.browser_fetcher import BrowserFetcher, FetchResult
from search_on_prem_mcp.modules.config import Settings
from search_on_prem_mcp.modules.links import extract_http_links
from search_on_prem_mcp.modules.markdown import MarkdownConverter

FetchCallable = Callable[[str, float | None], Awaitable[FetchResult]]


class SearchService:
    """Small service exposing search and scrape primitives."""

    def __init__(
        self,
        settings: Settings,
        fetcher: BrowserFetcher | None = None,
        converter: MarkdownConverter | None = None,
    ) -> None:
        self._settings = settings
        self._fetch = fetcher.fetch if fetcher else BrowserFetcher(settings).fetch
        self._converter = converter or MarkdownConverter()

    async def scrape_url(
        self,
        url: str,
        timeout_seconds: float | None = None,
        max_markdown_chars: int = 12_000,
    ) -> dict[str, object]:
        """Fetch one page with nodriver and convert it to markdown."""
        self._validate_url(url)
        result = await self._fetch(url, timeout_seconds)
        markdown = self._converter.html_to_markdown(result.html)
        return {
            "url": result.url,
            "final_url": result.final_url,
            "elapsed_seconds": round(result.elapsed_seconds, 3),
            "markdown": markdown[:max_markdown_chars],
            "truncated": len(markdown) > max_markdown_chars,
        }

    async def scrape_parallel_urls(
        self,
        urls: list[str],
        timeout_seconds: float | None = None,
        max_markdown_chars: int = 12_000,
    ) -> dict[str, object]:
        """Fetch many pages concurrently; single-page failures stay isolated."""
        semaphore = asyncio.Semaphore(self._settings.max_concurrency)

        async def scrape_one(url: str) -> dict[str, object]:
            async with semaphore:
                try:
                    return await self.scrape_url(
                        url,
                        timeout_seconds=timeout_seconds,
                        max_markdown_chars=max_markdown_chars,
                    )
                except TimeoutError:
                    return {"url": url, "status": "timeout", "note": "single page timed out"}
                except Exception as exc:  # noqa: BLE001 - tool result must isolate errors
                    return {"url": url, "status": "error", "error": str(exc)}

        return {"results": await asyncio.gather(*(scrape_one(url) for url in urls))}

    async def search_parallel(
        self,
        query: str,
        templates: str,
        timeout_seconds: float | None = None,
        max_results_per_source: int = 10,
    ) -> dict[str, object]:
        """Run query across comma-separated search templates in parallel."""
        source_urls = build_search_urls(query=query, templates=templates)
        semaphore = asyncio.Semaphore(self._settings.max_concurrency)

        async def search_one(source_url: str) -> dict[str, object]:
            async with semaphore:
                try:
                    result = await self._fetch(source_url, timeout_seconds)
                    links = extract_http_links(
                        result.html,
                        result.final_url,
                        max_results_per_source,
                    )
                    return {
                        **asdict(result),
                        "elapsed_seconds": round(result.elapsed_seconds, 3),
                        "found_urls": links,
                    }
                except TimeoutError:
                    return {
                        "url": source_url,
                        "status": "timeout",
                        "note": "single search page timed out; use scrape_url or scrape_parallel_urls for found URLs from other sources",
                    }
                except Exception as exc:  # noqa: BLE001 - tool result must isolate errors
                    return {"url": source_url, "status": "error", "error": str(exc)}

        sources = await asyncio.gather(*(search_one(url) for url in source_urls))
        found_urls = _dedupe_urls(
            url for source in sources for url in source.get("found_urls", [])
        )
        return {
            "query": query,
            "source_urls": source_urls,
            "sources": sources,
            "found_urls": found_urls,
            "agent_note": "After search-parallel, call scrape_url for one URL or scrape_parallel_urls for many found_urls.",
        }

    @staticmethod
    def _validate_url(url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            msg = "Only absolute http(s) URLs are supported."
            raise ValueError(msg)


def build_search_urls(query: str, templates: str) -> list[str]:
    """Replace {%s} in comma-separated URL templates with URL-encoded query."""
    encoded_query = quote_plus(query)
    parsed_templates = [item.strip() for item in templates.split(",") if item.strip()]
    if not parsed_templates:
        msg = "At least one search template is required."
        raise ValueError(msg)

    urls = []
    for template in parsed_templates:
        if "{%s}" not in template:
            msg = f"Search template must contain '{{%s}}': {template}"
            raise ValueError(msg)
        url = template.replace("{%s}", encoded_query)
        SearchService._validate_url(url)
        urls.append(url)
    return urls


def _dedupe_urls(urls: object) -> list[str]:
    results: list[str] = []
    seen: set[str] = set()
    for url in urls:
        if isinstance(url, str) and url not in seen:
            seen.add(url)
            results.append(url)
    return results
