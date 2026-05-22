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
