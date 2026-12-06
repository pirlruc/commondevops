"""Markdown inline and reference link destination scanner.

Extracts link destinations from inline ``](...)`` syntax (supporting nested
parentheses and ``<...>`` wrappers) and reference-style link definitions.
"""

from __future__ import annotations

import re

from doc_links_fences import strip_title

REF_DEF = re.compile(r"^\s*\[[^\]]+\]:\s+(\S+)")


def _read_angle_dest(text: str, start: int) -> tuple[str | None, int]:
    """Read a ``<destination>`` starting at ``start`` (the ``<``).

    Args:
        text: Markdown document text.
        start: Index of the opening ``<`` character.

    Returns:
        Tuple of extracted destination (or None) and next scan index.
    """
    end = text.find(">", start + 1)
    if end == -1:
        return None, start + 1
    close = text.find(")", end + 1)
    return text[start + 1 : end].strip(), (close + 1 if close != -1 else end + 1)


def _read_paren_dest(text: str, start: int) -> tuple[str | None, int]:
    """Read an unbracketed destination with nested parentheses.

    Args:
        text: Markdown document text.
        start: Index immediately after ``](`` and optional leading whitespace.

    Returns:
        Tuple of extracted destination (or None) and next scan index.
    """
    depth = 1
    index = start
    while index < len(text):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return strip_title(text[start:index]), index + 1
        index += 1
    return None, start + 1


def read_inline_destination(text: str, start: int) -> tuple[str | None, int]:
    """Read the destination of a ``](`` link starting at ``start`` (after ``](``).

    Args:
        text: Markdown document text.
        start: Index immediately following ``](``.

    Returns:
        Tuple of extracted destination (or None) and next scan index.
    """
    index = start
    while index < len(text) and text[index] in " \t":
        index += 1
    if index >= len(text):
        return None, index
    if text[index] == "<":
        return _read_angle_dest(text, index)
    return _read_paren_dest(text, index)


def iter_destinations(text: str) -> list[str]:
    """Return inline and reference-style markdown destinations.

    Args:
        text: Markdown text with fenced blocks already stripped.

    Returns:
        Ordered list of raw destination strings found in ``text``.
    """
    dests: list[str] = []
    index = 0
    while (start := text.find("](", index)) != -1:
        dest, index = read_inline_destination(text, start + 2)
        if dest:
            dests.append(dest)
    for line in text.splitlines():
        match = REF_DEF.match(line)
        if match:
            dests.append(strip_title(match.group(1)))
    return dests
