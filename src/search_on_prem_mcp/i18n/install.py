"""Wiring: put ``_meta["pl.tafeen/i18n"]`` on every JSON-RPC answer, HTTP headers."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.shared.message import SessionMessage
from mcp.types import JSONRPCMessage, JSONRPCRequest, JSONRPCResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from search_on_prem_mcp.i18n.catalog import (
    META_KEY,
    capability,
    item_meta,
    negotiate,
    server_meta,
    summary,
    with_meta,
)

# list method -> (result key, catalog kind, item key field)
_LISTS = {
    "tools/list": ("tools", "tools", "name"),
    "prompts/list": ("prompts", "prompts", "name"),
    "resources/list": ("resources", "resources", "uri"),
    "resources/templates/list": ("resourceTemplates", "resources", "uriTemplate"),
}


def localize_result(
    method: str, params: Mapping[str, Any], result: dict[str, Any], locale: str
) -> dict[str, Any]:
    """Add the display-text block to one JSON-RPC result; model-facing fields are untouched."""
    if method == "initialize":
        capabilities = dict(result.get("capabilities") or {})
        experimental = dict(capabilities.get("experimental") or {})
        experimental[META_KEY] = capability()
        result = {
            **result,
            "capabilities": {**capabilities, "experimental": experimental},
        }
        return with_meta(result, server_meta(locale))
    if method in _LISTS:
        list_key, kind, id_key = _LISTS[method]
        items = [
            with_meta(
                item,
                item_meta(
                    locale,
                    kind,
                    str(item.get(id_key)),
                    (
                        item.get("title") or item.get("name") or "",
                        item.get("description") or "",
                    ),
                ),
            )
            for item in result.get(list_key) or []
        ]
        return {**result, list_key: items}
    if method == "tools/call":
        text = summary(
            locale,
            str(params.get("name", "")),
            result.get("structuredContent"),
            bool(result.get("isError")),
        )
        return with_meta(result, {"locale": locale, "summary": text})
    return result


def _accept_language(message: SessionMessage) -> str | None:
    request = getattr(message.metadata, "request_context", None)
    headers = getattr(request, "headers", None)
    return headers.get("accept-language") if headers is not None else None


class _Pending:
    """Request id -> (method, params, locale) of requests whose answers get display text."""

    def __init__(self) -> None:
        self.requests: dict[Any, tuple[str, dict[str, Any], str]] = {}

    def note(self, message: SessionMessage | Exception) -> None:
        if not isinstance(message, SessionMessage):
            return
        root = message.message.root
        if isinstance(root, JSONRPCRequest) and (
            root.method == "initialize"
            or root.method in _LISTS
            or root.method == "tools/call"
        ):
            params = root.params or {}
            self.requests[root.id] = (
                root.method,
                params,
                negotiate(_accept_language(message), params.get("_meta")),
            )

    def localize(self, message: SessionMessage) -> SessionMessage:
        root = message.message.root
        if not isinstance(root, JSONRPCResponse) or root.id not in self.requests:
            return message
        method, params, locale = self.requests.pop(root.id)
        result = localize_result(method, params, root.result, locale)
        response = root.model_copy(update={"result": result})
        return SessionMessage(JSONRPCMessage(response), metadata=message.metadata)


class _ReadStream:
    def __init__(self, inner: Any, pending: _Pending) -> None:
        self._inner, self._pending = inner, pending

    async def receive(self) -> Any:
        message = await self._inner.receive()
        self._pending.note(message)
        return message

    def __aiter__(self) -> _ReadStream:
        return self

    async def __anext__(self) -> Any:
        message = await self._inner.__anext__()
        self._pending.note(message)
        return message

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    async def __aenter__(self) -> _ReadStream:
        await self._inner.__aenter__()
        return self

    async def __aexit__(self, *exc: object) -> Any:
        return await self._inner.__aexit__(*exc)


class _WriteStream:
    def __init__(self, inner: Any, pending: _Pending) -> None:
        self._inner, self._pending = inner, pending

    async def send(self, message: SessionMessage) -> None:
        await self._inner.send(self._pending.localize(message))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    async def __aenter__(self) -> _WriteStream:
        await self._inner.__aenter__()
        return self

    async def __aexit__(self, *exc: object) -> Any:
        return await self._inner.__aexit__(*exc)


def install(mcp: FastMCP) -> None:
    """Localise every session of ``mcp`` (stdio and Streamable HTTP alike)."""
    server = mcp._mcp_server
    original_run = server.run

    async def run(
        read_stream: Any, write_stream: Any, *args: Any, **kwargs: Any
    ) -> Any:
        pending = _Pending()
        return await original_run(
            _ReadStream(read_stream, pending),
            _WriteStream(write_stream, pending),
            *args,
            **kwargs,
        )

    server.run = run  # type: ignore[method-assign]


class LanguageHeaders:
    """ASGI middleware: ``Content-Language`` and ``Vary: Accept-Language`` on HTTP answers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        locale = negotiate(Headers(scope=scope).get("accept-language"))

        async def send_with_language(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Language"] = locale
                headers.append("Vary", "Accept-Language")
            await send(message)

        await self.app(scope, receive, send_with_language)
