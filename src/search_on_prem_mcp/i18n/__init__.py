"""Display-text localisation for the MCP server (Tafeen MCP i18n contract v1).

The model always reads English: tool names, titles, descriptions, schemas, instructions
and tool result ``content`` never change with the locale. People-facing text (what an MCP
client shows in its UI) is localised into ``_meta["pl.tafeen/i18n"]`` from ``Accept-Language``
(HTTP) or a per-request ``params._meta["pl.tafeen/locale"]`` override (stdio and HTTP).
``en`` is the default and the fallback for anything unsupported; never an error.

``install(mcp)`` (in ``install``) wraps the low-level server's message streams, so every JSON-RPC answer
(``initialize``, the lists, ``tools/call``) gets its block whatever the transport.
"""

from search_on_prem_mcp.i18n.catalog import (
    CATALOG,
    DEFAULT_LOCALE,
    LOCALE_META_KEY,
    LOCALES,
    META_KEY,
    capability,
    negotiate,
    parse_accept_language,
    summary,
)
from search_on_prem_mcp.i18n.install import LanguageHeaders, install, localize_result

__all__ = [
    "CATALOG",
    "DEFAULT_LOCALE",
    "LOCALES",
    "LOCALE_META_KEY",
    "META_KEY",
    "LanguageHeaders",
    "capability",
    "install",
    "localize_result",
    "negotiate",
    "parse_accept_language",
    "summary",
]
