# search-on-prem-mcp

Bare-minimum Python MCP server exposing parallel search and scraping tools.
It uses:

- `nodriver` to open pages in Chromium and download rendered HTML.
- `markitdown[pdf, docx, pptx]` to convert fetched HTML into Markdown-friendly text.
- `uv` for dependency and command execution.

## Tools

1. `search-parallel`
   - Inputs: `query`, `templates`, optional `timeout_seconds`, `max_results_per_source`.
   - `templates` is a comma-separated list with `{%s}` placeholders, for example:
     `https://my-search-1={%s},https://my-search-2={%s}`.
   - Runs the search pages in parallel and returns `found_urls`.
   - If a single search page times out, it is noted in that source result; other pages still return.
   - Agent note: after `search-parallel`, call `scrape_url` or `scrape_parallel_urls` for URLs from `found_urls`.

2. `scrape_url`
   - Fetches one absolute `http`/`https` URL with nodriver.
   - Parses rendered HTML through MarkItDown.

3. `scrape_parallel_urls`
   - Fetches multiple URLs concurrently.
   - Per-page errors/timeouts are returned in each result instead of failing the whole batch.

## Streamable HTTP (optional)

stdio is the default. To serve MCP over HTTP at `/mcp`:

```bash
SEARCH_MCP_TRANSPORT=streamable-http SEARCH_MCP_HOST=127.0.0.1 SEARCH_MCP_PORT=8000 uv run search-on-prem-mcp
```

## Languages (Tafeen MCP i18n contract v1)

Supported locales: `en` (default) and `pl`. The model always gets English: tool names,
titles, descriptions, input schemas and tool results stay the same in every locale.
Text for people is under `_meta["pl.tafeen/i18n"]`:

- `initialize` result: `{locale, locales, title, description}` and
  `capabilities.experimental["pl.tafeen/i18n"] = {"locales": ["en", "pl"], "default": "en"}`;
- each tool (and any prompt or resource) in its list: `{locale, title, description}`;
- `tools/call` results: `{locale, summary}`, a one-line outcome.

The locale is chosen per request: `params._meta["pl.tafeen/locale"]` (works on stdio too),
then the `Accept-Language` header (HTTP), else `en`. Unknown locales fall back to `en`,
never an error. HTTP answers carry `Content-Language` and `Vary: Accept-Language`.
Display strings live in `src/search_on_prem_mcp/i18n/catalog.py`. A new tool needs an `en`
and a `pl` entry there, or `tests/test_mcp_i18n.py` fails.

## Proxy configuration

Create your own env file from the example:

```bash
cp .env.example .env
```

Set lowercase proxy variables in the environment used by your MCP host:

```bash
export http_proxy="http://user:pass@mobile-proxy.example:8000"
export https_proxy="http://user:pass@mobile-proxy.example:8000"
```

Use mobile/rotating residential proxies where legally and contractually allowed. They are often more reliable for search/scrape workflows than datacenter proxies.

## Install and run

```bash
uv sync
uv run search-on-prem-mcp
```

Example MCP command:

```json
{
  "command": "uv",
  "args": ["run", "search-on-prem-mcp"],
  "env": {
    "http_proxy": "http://user:pass@mobile-proxy.example:8000",
    "https_proxy": "http://user:pass@mobile-proxy.example:8000"
  }
}
```

## Development

```bash
just test
just lint-format
```
