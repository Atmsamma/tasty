"""
Tasty — Web fetch tool.

Fetches and extracts text content from web pages for knowledge discovery.
"""

from __future__ import annotations

import logging
import re

import httpx

logger = logging.getLogger("tasty.tools.web_fetch")


def fetch_url(url: str, max_chars: int = 10000) -> str:
    """Fetch a URL and extract readable text content."""
    try:
        resp = httpx.get(
            url,
            timeout=30.0,
            follow_redirects=True,
            headers={"User-Agent": "Tasty/1.0 (knowledge-graph-agent)"},
        )
        resp.raise_for_status()

        content_type = resp.headers.get("content-type", "")

        if "json" in content_type:
            return resp.text[:max_chars]
        elif "text" in content_type or "html" in content_type:
            text = _extract_text_from_html(resp.text)
            return text[:max_chars]
        else:
            return f"[Binary content: {content_type}]"

    except httpx.HTTPError as e:
        return f"[Error fetching {url}: {e}]"


def _extract_text_from_html(html: str) -> str:
    """Simple HTML to text extraction without heavy dependencies."""
    # Remove script and style blocks
    text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)

    # Replace block elements with newlines
    text = re.sub(r"<(p|div|br|h[1-6]|li|tr)[^>]*>", "\n", text, flags=re.IGNORECASE)

    # Remove remaining tags
    text = re.sub(r"<[^>]+>", " ", text)

    # Decode common entities
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&nbsp;", " ")

    # Collapse whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)

    return text.strip()
