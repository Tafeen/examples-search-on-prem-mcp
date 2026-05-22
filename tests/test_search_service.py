from __future__ import annotations

import asyncio

import pytest

from search_on_prem_mcp.modules.browser_fetcher import FetchResult
from search_on_prem_mcp.modules.config import Settings
from search_on_prem_mcp.modules.search import SearchService, build_search_urls


class FakeFetcher:
    def __init__(
        self, pages: dict[str, str], delays: dict[str, float] | None = None
    ) -> None:
        self.pages = pages
        self.delays = delays or {}
        self.seen_proxy = None

    async def fetch(self, url: str, timeout_seconds: float | None) -> FetchResult:
        delay = self.delays.get(url, 0)
        if timeout_seconds is not None and delay > timeout_seconds:
            raise TimeoutError
        if delay:
            await asyncio.sleep(delay)
        return FetchResult(
            url=url,
            final_url=url,
            html=self.pages[url],
            elapsed_seconds=delay,
        )


class FakeConverter:
    def html_to_markdown(self, html: str, filename: str = "page.html") -> str:
        return f"markdown:{html}"


def make_service(fetcher: FakeFetcher) -> SearchService:
    return SearchService(
        Settings(default_timeout_seconds=1, max_concurrency=2),
        fetcher=fetcher,  # type: ignore[arg-type]
        converter=FakeConverter(),  # type: ignore[arg-type]
    )


def test_build_search_urls_encodes_query_and_requires_placeholder() -> None:
    urls = build_search_urls(
        "two words",
        "https://my-search-1.example/search?q={%s}, https://my-search-2.example/{%s}",
    )

    assert urls == [
        "https://my-search-1.example/search?q=two+words",
        "https://my-search-2.example/two+words",
    ]

    with pytest.raises(ValueError, match="must contain"):
        build_search_urls("x", "https://example.test/search")


@pytest.mark.asyncio
async def test_search_parallel_extracts_links_and_isolates_timeout() -> None:
    fast_url = "https://my-search-1.example/python"
    slow_url = "https://my-search-2.example/python"
    fetcher = FakeFetcher(
        pages={
            fast_url: '<a href="/one">One</a><a href="https://target.example/two#x">Two</a>',
            slow_url: "never returned",
        },
        delays={slow_url: 5},
    )
    service = make_service(fetcher)

    result = await service.search_parallel(
        "python",
        "https://my-search-1.example/{%s},https://my-search-2.example/{%s}",
        timeout_seconds=1,
    )

    assert result["found_urls"] == [
        "https://my-search-1.example/one",
        "https://target.example/two",
    ]
    assert result["sources"][1]["status"] == "timeout"
    assert "scrape_url" in result["agent_note"]


@pytest.mark.asyncio
async def test_scrape_url_converts_with_markitdown_adapter() -> None:
    url = "https://example.test/page"
    service = make_service(FakeFetcher({url: "<h1>Hello</h1>"}))

    result = await service.scrape_url(url, max_markdown_chars=20)

    assert result["markdown"] == "markdown:<h1>Hello</"
    assert result["truncated"] is True


@pytest.mark.asyncio
async def test_scrape_parallel_urls_keeps_single_page_errors_in_response() -> None:
    ok_url = "https://example.test/ok"
    missing_url = "https://example.test/missing"
    service = make_service(FakeFetcher({ok_url: "<p>OK</p>"}))

    result = await service.scrape_parallel_urls([ok_url, missing_url])

    assert result["results"][0]["markdown"].startswith("markdown:")
    assert result["results"][1]["status"] == "error"
