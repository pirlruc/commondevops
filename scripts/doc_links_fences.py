"""Markdown fence stripping and destination normalization for link linting.

Provides helpers that blank out fenced code blocks, strip optional link titles,
and normalize relative filesystem paths from raw markdown link destinations.
"""

from __future__ import annotations

import re
from urllib.parse import unquote

FENCE_OPEN = re.compile(r"^(`{3,}|~{3,})")
ABS_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#")


def _fence_marker(line: str) -> str | None:
    """Return the fence marker on ``line``, or None.

    Args:
        line: Single markdown source line.

    Returns:
        Opening/closing fence string (backticks or tildes), or None.
    """
    match = FENCE_OPEN.match(line.lstrip())
    return match.group(1) if match else None


def _fence_step(line: str, fence: str | None) -> tuple[str | None, str]:
    """Advance fence state for one line and return ``(new_fence, emitted_text)``.

    Args:
        line: Single markdown source line (with optional trailing newline).
        fence: Active opening fence marker, or None outside a fenced block.

    Returns:
        Tuple of updated fence marker and text to emit for this line.
    """
    marker = _fence_marker(line)
    blank = "\n" if line.endswith("\n") else ""
    if fence is None:
        return (marker, blank) if marker else (None, line)
    if marker and line.lstrip().startswith(fence):
        return None, blank
    return fence, blank


def strip_fences(text: str) -> str:
    """Blank out fenced code blocks so example links are not linted.

    Args:
        text: Raw markdown document text.

    Returns:
        Markdown text with fenced code lines replaced by blank lines.
    """
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        fence, piece = _fence_step(line, fence)
        out.append(piece)
    return "".join(out)


def strip_title(inner: str) -> str:
    """Drop an optional markdown link title from a destination.

    Args:
        inner: Raw text inside ``(...)`` or following a reference definition.

    Returns:
        Destination URL/path without surrounding angle brackets or title.
    """
    text = inner.strip()
    if not text:
        return ""
    if text.startswith("<"):
        end = text.find(">")
        return text[1:end].strip() if end != -1 else text
    for quote in (' "', " '", " ("):
        idx = text.find(quote)
        if idx > 0:
            return text[:idx].strip()
    return text.split()[0]


def path_from_destination(raw: str) -> str | None:
    """Return a relative filesystem path, or None when the dest is skipped.

    Args:
        raw: Extracted markdown destination string.

    Returns:
        URL-unquoted relative path without fragment/query, or None for external links.
    """
    link = unquote(raw.strip())
    if not link or link.startswith(ABS_PREFIXES):
        return None
    path_only = link.split("#", 1)[0].split("?", 1)[0].strip()
    return path_only or None
