"""MCP server (stdio, or Streamable HTTP when asked) exposing search and scrape tools."""

from __future__ import annotations

import logging
import os
import sys

from mcp.server.fastmcp import FastMCP

from search_on_prem_mcp import i18n
from search_on_prem_mcp.modules.config import load_settings
from search_on_prem_mcp.modules.search import SearchService

logging.basicConfig(stream=sys.stderr, level=logging.INFO)

mcp = FastMCP("search-on-prem-mcp")
i18n.install(mcp)
_service = SearchService(load_settings())


@mcp.tool(name="search-parallel")
async def search_parallel(
    query: str,
    templates: str,
    timeout_seconds: float | None = None,
    max_results_per_source: int = 10,
) -> dict[str, object]:
    """Search many template URLs in parallel.

    `templates` must be comma-separated and use the placeholder `{%s}`, for example:
    `https://my-search-1={%s},https://my-search-2={%s}`.

    The LLM/client should choose `timeout_seconds` for the target pages. If one
    source times out, that timeout is noted and other sources still return.
    After this tool, call `scrape_url` or `scrape_parallel_urls` for found URLs.
    """
    return await _service.search_parallel(
        query=query,
        templates=templates,
        timeout_seconds=timeout_seconds,
        max_results_per_source=max_results_per_source,
    )


@mcp.tool(name="scrape_url")
async def scrape_url(
    url: str,
    timeout_seconds: float | None = None,
    max_markdown_chars: int = 12_000,
) -> dict[str, object]:
    """Fetch one URL with nodriver and parse rendered HTML via MarkItDown."""
    return await _service.scrape_url(
        url=url,
        timeout_seconds=timeout_seconds,
        max_markdown_chars=max_markdown_chars,
    )


@mcp.tool(name="scrape_parallel_urls")
async def scrape_parallel_urls(
    urls: list[str],
    timeout_seconds: float | None = None,
    max_markdown_chars: int = 12_000,
) -> dict[str, object]:
    """Fetch many URLs in parallel and parse each page via MarkItDown."""
    return await _service.scrape_parallel_urls(
        urls=urls,
        timeout_seconds=timeout_seconds,
        max_markdown_chars=max_markdown_chars,
    )


def http_app() -> i18n.LanguageHeaders:
    """Streamable HTTP ASGI app with ``Content-Language``/``Vary`` headers."""
    return i18n.LanguageHeaders(mcp.streamable_http_app())


def main() -> None:
    """Run the MCP server: stdio by default, Streamable HTTP when
    ``SEARCH_MCP_TRANSPORT=streamable-http`` (``SEARCH_MCP_HOST``/``SEARCH_MCP_PORT``,
    default ``127.0.0.1:8000``, endpoint ``/mcp``)."""
    if os.getenv("SEARCH_MCP_TRANSPORT", "stdio") == "streamable-http":
        import uvicorn

        host = os.getenv("SEARCH_MCP_HOST", "127.0.0.1")
        port = int(os.getenv("SEARCH_MCP_PORT", "8000"))
        uvicorn.run(http_app(), host=host, port=port)
        return
    mcp.run()


if __name__ == "__main__":
    main()
