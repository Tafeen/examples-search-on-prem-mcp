"""HTML to Markdown conversion through MarkItDown."""

from __future__ import annotations

import io

from markitdown import MarkItDown, StreamInfo


class MarkdownConverter:
    """Convert rendered pages to markdown for LLM-friendly responses."""

    def __init__(self) -> None:
        self._converter = MarkItDown()

    def html_to_markdown(self, html: str, filename: str = "page.html") -> str:
        """Convert HTML content to Markdown with MarkItDown."""
        stream = io.BytesIO(html.encode("utf-8", errors="replace"))
        stream_info = StreamInfo(
            extension=".html",
            mimetype="text/html",
            filename=filename,
        )
        result = self._converter.convert_stream(stream, stream_info=stream_info)
        return result.markdown
