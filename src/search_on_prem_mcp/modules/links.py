"""Link extraction helpers."""

from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.hrefs.append(value)


def extract_http_links(html: str, base_url: str, limit: int) -> list[str]:
    """Extract unique absolute HTTP(S) links from HTML."""
    parser = _AnchorParser()
    parser.feed(html)

    links: list[str] = []
    seen: set[str] = set()
    for href in parser.hrefs:
        absolute_url = urljoin(base_url, href)
        clean_url = urldefrag(absolute_url).url
        parsed = urlparse(clean_url)
        if parsed.scheme not in {"http", "https"} or clean_url in seen:
            continue
        seen.add(clean_url)
        links.append(clean_url)
        if len(links) >= limit:
            break
    return links
