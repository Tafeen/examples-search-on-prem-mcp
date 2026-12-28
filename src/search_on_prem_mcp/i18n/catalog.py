"""Negotiation and display-text catalog of the Tafeen MCP i18n contract v1."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

LOCALES = ("en", "pl")
DEFAULT_LOCALE = "en"
META_KEY = "pl.tafeen/i18n"
LOCALE_META_KEY = "pl.tafeen/locale"


# --------------------------------------------------------------------------- #
# Negotiation
# --------------------------------------------------------------------------- #
def _match(tag: Any) -> str | None:
    """Primary subtag match: ``pl-PL`` -> ``pl``; ``None`` if unsupported."""
    if not isinstance(tag, str):
        return None
    primary = tag.strip().replace("_", "-").split("-", 1)[0].casefold()
    return primary if primary in LOCALES else None


def _quality(params: list[str]) -> float:
    for param in params:
        key, _, value = param.partition("=")
        if key.strip().casefold() == "q":
            try:
                return float(value)
            except ValueError:
                return 0.0
    return 1.0


def parse_accept_language(header: str | None) -> str | None:
    """Best supported locale from an ``Accept-Language`` header, by q-value."""
    if not header or not isinstance(header, str):
        return None
    ranked: list[tuple[float, int, str]] = []
    for index, part in enumerate(header[:1024].split(",")):
        tag, *params = (p.strip() for p in part.split(";"))
        quality = _quality(params)
        if tag and quality > 0:
            ranked.append((-quality, index, tag))
    for _q, _i, tag in sorted(ranked):
        if tag == "*":
            return DEFAULT_LOCALE
        matched = _match(tag)
        if matched:
            return matched
    return None


def negotiate(accept_language: str | None, meta: Any = None) -> str:
    """Display locale of one request: ``_meta`` override > header > ``en``."""
    if isinstance(meta, Mapping):
        override = _match(meta.get(LOCALE_META_KEY))
        if override:
            return override
    return parse_accept_language(accept_language) or DEFAULT_LOCALE


def capability() -> dict[str, Any]:
    return {"locales": list(LOCALES), "default": DEFAULT_LOCALE}


# --------------------------------------------------------------------------- #
# Catalog
# --------------------------------------------------------------------------- #
# Short, friendly display texts for people; the model-facing English stays untouched.
CATALOG: dict[str, dict[str, Any]] = {
    "en": {
        "server": {
            "title": "Search On-Prem",
            "description": "Search several search pages at once and read web pages as text.",
        },
        "tools": {
            "search-parallel": (
                "Parallel search",
                "Search several search pages at once and collect the links they find.",
            ),
            "scrape_url": (
                "Read a page",
                "Open one web page and turn it into readable text.",
            ),
            "scrape_parallel_urls": (
                "Read many pages",
                "Open several web pages at once and turn each into text.",
            ),
        },
        "prompts": {},
        "resources": {},
        "summary": {
            "error": "The search server could not do that.",
            "search-parallel": "Found {n} link(s) for “{query}”.",
            "scrape_url": "Read the page {url}.",
            "scrape_parallel_urls": "Read {ok} of {n} page(s).",
        },
    },
    "pl": {
        "server": {
            "title": "Search On-Prem",
            "description": "Przeszukuj kilka wyszukiwarek naraz i czytaj strony internetowe jako tekst.",
        },
        "tools": {
            "search-parallel": (
                "Wyszukiwanie równoległe",
                "Przeszukuje kilka wyszukiwarek jednocześnie i zbiera znalezione linki.",
            ),
            "scrape_url": (
                "Odczytaj stronę",
                "Otwiera jedną stronę internetową i zamienia ją na czytelny tekst.",
            ),
            "scrape_parallel_urls": (
                "Odczytaj wiele stron",
                "Otwiera kilka stron naraz i zamienia każdą z nich na tekst.",
            ),
        },
        "prompts": {},
        "resources": {},
        "summary": {
            "error": "Serwer wyszukiwania nie mógł tego zrobić.",
            "search-parallel": "Znalezione linki dla „{query}”: {n}.",
            "scrape_url": "Odczytano stronę {url}.",
            "scrape_parallel_urls": "Odczytane strony: {ok} z {n}.",
        },
    },
}


def block(locale: str, title: str, description: str, **extra: Any) -> dict[str, Any]:
    return {"locale": locale, "title": title, "description": description, **extra}


def server_meta(locale: str) -> dict[str, Any]:
    texts = CATALOG[locale]["server"]
    return block(locale, texts["title"], texts["description"], locales=list(LOCALES))


def item_meta(
    locale: str, kind: str, key: str, fallback: tuple[str, str]
) -> dict[str, Any]:
    """``_meta["pl.tafeen/i18n"]`` for a tool, prompt or resource."""
    entry = CATALOG[locale][kind].get(key) or CATALOG[DEFAULT_LOCALE][kind].get(key)
    title, description = entry or fallback
    return block(locale, title, description)


def with_meta(obj: dict[str, Any], i18n: dict[str, Any]) -> dict[str, Any]:
    """Copy of ``obj`` with the i18n block merged into its ``_meta`` (other keys kept)."""
    meta = dict(obj.get("_meta") or {})
    meta[META_KEY] = i18n
    return obj | {"_meta": meta}


def summary(locale: str, tool: str, data: Any, is_error: bool) -> str:
    """One human line describing a tool call's outcome (``data`` is ``structuredContent``)."""
    texts = CATALOG[locale]["summary"]
    if is_error or not isinstance(data, dict):
        return str(texts["error"])
    template = texts.get(tool)
    if not template:
        return ""
    results = data.get("results") if isinstance(data.get("results"), list) else []
    values = {
        "n": len(data.get("found_urls") or results),
        "ok": sum(1 for r in results if isinstance(r, dict) and "markdown" in r),
        "query": data.get("query") or "",
        "url": data.get("final_url") or data.get("url") or "",
    }
    return str(template).format(**values)
