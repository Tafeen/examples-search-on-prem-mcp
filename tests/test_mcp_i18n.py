"""MCP i18n contract v1: English for the model, localised ``_meta`` for people."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from mcp import types
from mcp.shared.memory import create_connected_server_and_client_session
from test_search_service import FakeConverter, FakeFetcher

from search_on_prem_mcp import i18n, server
from search_on_prem_mcp.modules.search import SearchService

META = "pl.tafeen/i18n"
INIT = {
    "protocolVersion": "2025-11-25",
    "capabilities": {},
    "clientInfo": {"name": "t", "version": "1"},
}
HEADERS = {"accept": "application/json, text/event-stream"}


@pytest.mark.parametrize(
    ("header", "meta", "expected"),
    [
        (None, None, "en"),
        ("", None, "en"),
        ("pl", None, "pl"),
        ("pl-PL,pl;q=0.9,en;q=0.8", None, "pl"),
        ("pl-PL,pl;q=0.9", None, "pl"),
        ("en-US,en;q=0.9,pl;q=0.8", None, "en"),
        ("de", None, "en"),
        ("de-DE,pl;q=0.5", None, "pl"),
        ("en;q=0.2, pl;q=0.9", None, "pl"),
        ("pl;q=0, en", None, "en"),
        ("*", None, "en"),
        ("garbage;;;q=x", None, "en"),
        ("en", {"pl.tafeen/locale": "pl"}, "pl"),
        ("pl", {"pl.tafeen/locale": "en-GB"}, "en"),
        ("pl", {"pl.tafeen/locale": "de"}, "pl"),
        ("pl", "not a dict", "pl"),
    ],
)
def test_negotiate(header: str | None, meta: Any, expected: str) -> None:
    assert i18n.negotiate(header, meta) == expected


async def test_catalog_covers_every_tool_prompt_and_resource() -> None:
    tools = {t.name for t in await server.mcp.list_tools()}
    prompts = {p.name for p in await server.mcp.list_prompts()}
    resources = {str(r.uri) for r in await server.mcp.list_resources()}
    templates = {t.uriTemplate for t in await server.mcp.list_resource_templates()}
    assert tools == {"search-parallel", "scrape_url", "scrape_parallel_urls"}
    for locale in i18n.LOCALES:
        catalog = i18n.CATALOG[locale]
        assert set(catalog["tools"]) == tools, locale
        assert tools <= set(catalog["summary"]), locale
        assert prompts <= set(catalog["prompts"]), locale
        assert resources | templates <= set(catalog["resources"]), locale
        assert all(title and text for title, text in catalog["tools"].values())
    polish = json.dumps(i18n.CATALOG["pl"], ensure_ascii=False)
    assert any(ch in polish for ch in "ąćęłńóśźż")


# --------------------------------------------------------------------------- #
# stdio path (in-memory session: no headers, only the _meta override)
# --------------------------------------------------------------------------- #
async def test_stdio_defaults_to_english_and_honours_meta_override() -> None:
    async with create_connected_server_and_client_session(
        server.mcp._mcp_server
    ) as client:
        english = await client.list_tools()
        assert {t.meta[META]["locale"] for t in english.tools} == {"en"}

        request = types.ClientRequest(
            types.ListToolsRequest(
                params=types.PaginatedRequestParams(_meta={"pl.tafeen/locale": "pl"})
            )
        )
        polish = await client.send_request(request, types.ListToolsResult)
        by_name = {t.name: t for t in polish.tools}
        assert by_name["scrape_url"].meta[META] == {
            "locale": "pl",
            "title": "Odczytaj stronę",
            "description": "Otwiera jedną stronę internetową i zamienia ją na czytelny tekst.",
        }
        for tool in english.tools:
            assert by_name[tool.name].description == tool.description
            assert by_name[tool.name].inputSchema == tool.inputSchema


# --------------------------------------------------------------------------- #
# Streamable HTTP path
# --------------------------------------------------------------------------- #
@asynccontextmanager
async def serve(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    """The HTTP app in front of a fake browser (entered in the test's own task)."""
    monkeypatch.setattr(server.mcp.settings, "stateless_http", True)
    monkeypatch.setattr(server.mcp.settings, "json_response", True)
    monkeypatch.setattr(server.mcp, "_session_manager", None)
    fetcher = FakeFetcher({"https://example.test/a": "<p>hello</p>"})
    service = SearchService(
        server.load_settings(),
        fetcher=fetcher,  # type: ignore[arg-type]
        converter=FakeConverter(),  # type: ignore[arg-type]
    )
    monkeypatch.setattr(server, "_service", service)
    app = server.http_app()
    async with server.mcp.session_manager.run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            yield client


async def _rpc(
    client: httpx.AsyncClient,
    method: str,
    params: dict[str, Any],
    language: str | None = None,
) -> tuple[httpx.Response, dict[str, Any]]:
    headers = dict(HEADERS)
    if language is not None:
        headers["accept-language"] = language
    response = await client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "error" not in body, body
    return response, body["result"]


async def test_initialize_advertises_capability_and_server_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with serve(monkeypatch) as http:
        response, result = await _rpc(http, "initialize", INIT, "pl-PL,pl;q=0.9")
        assert response.headers["content-language"] == "pl"
        assert "Accept-Language" in response.headers["vary"]
        assert result["capabilities"]["experimental"][META] == {
            "locales": ["en", "pl"],
            "default": "en",
        }
        assert result["_meta"][META]["locale"] == "pl"
        assert result["_meta"][META]["locales"] == ["en", "pl"]
        assert "wyszukiwarek" in result["_meta"][META]["description"]

        response, result = await _rpc(http, "initialize", INIT)
        assert response.headers["content-language"] == "en"
        assert result["_meta"][META]["locale"] == "en"


async def test_tools_list_polish_display_text_with_english_model_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with serve(monkeypatch) as http:
        _, english = await _rpc(http, "tools/list", {})
        _, german = await _rpc(http, "tools/list", {}, "de")
        response, polish = await _rpc(http, "tools/list", {}, "pl")
        assert response.headers["content-language"] == "pl"

        assert {t["_meta"][META]["locale"] for t in english["tools"]} == {"en"}
        assert {t["_meta"][META]["locale"] for t in german["tools"]} == {"en"}
        english_by_name = {t["name"]: t for t in english["tools"]}
        for tool in polish["tools"]:
            block = tool["_meta"][META]
            expected_title, expected_text = i18n.CATALOG["pl"]["tools"][tool["name"]]
            assert block == {
                "locale": "pl",
                "title": expected_title,
                "description": expected_text,
            }
            source = english_by_name[tool["name"]]
            assert tool["description"] == source["description"]
            assert tool["inputSchema"] == source["inputSchema"]
        by_name = {t["name"]: t for t in polish["tools"]}
        assert (
            by_name["search-parallel"]["_meta"][META]["title"]
            == "Wyszukiwanie równoległe"
        )
        assert by_name["search-parallel"]["description"].startswith(
            "Search many template URLs in parallel."
        )

        override = {"_meta": {"pl.tafeen/locale": "en"}}
        _, overridden = await _rpc(http, "tools/list", override, "pl")
        assert {t["_meta"][META]["locale"] for t in overridden["tools"]} == {"en"}


async def test_other_lists_carry_locale(monkeypatch: pytest.MonkeyPatch) -> None:
    async with serve(monkeypatch) as http:
        for method, key in (
            ("prompts/list", "prompts"),
            ("resources/list", "resources"),
            ("resources/templates/list", "resourceTemplates"),
        ):
            _, result = await _rpc(http, method, {}, "pl")
            assert all(item["_meta"][META]["locale"] == "pl" for item in result[key])


async def test_tools_call_summary_localised_while_content_stays_english(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with serve(monkeypatch) as http:
        call = {"name": "scrape_url", "arguments": {"url": "https://example.test/a"}}
        _, polish = await _rpc(http, "tools/call", call, "pl")
        assert polish["_meta"][META] == {
            "locale": "pl",
            "summary": "Odczytano stronę https://example.test/a.",
        }
        _, english = await _rpc(http, "tools/call", call, "en")
        assert (
            english["_meta"][META]["summary"] == "Read the page https://example.test/a."
        )
        assert polish["content"] == english["content"]

        failed = {"name": "scrape_url", "arguments": {"url": "ftp://nope"}}
        _, error = await _rpc(http, "tools/call", failed, "pl")
        assert error["isError"]
        assert (
            error["_meta"][META]["summary"]
            == "Serwer wyszukiwania nie mógł tego zrobić."
        )
