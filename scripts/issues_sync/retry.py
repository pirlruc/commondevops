# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Retry policy for GitHub CLI calls."""

from __future__ import annotations

import re

RETRY_ATTEMPTS = 3
RETRY_SLEEP_SECONDS = 2
WRITE_DELAY_SECONDS = 1
RETRY_AFTER_CAP_SECONDS = 60
RETRY_HINTS = ("rate limit", "secondary rate", "abuse detection")
RETRY_AFTER_RE = re.compile(r"retry-after[:\s]+(\d+)", re.IGNORECASE)
SERVER_ERROR_RE = re.compile(r"\bHTTP 50[234]\b")


def is_retryable(stderr: str) -> bool:
    """Return True for a GitHub rate limit or a transient server error.

    HTTP 403 is retried only when a rate-limit / secondary-rate / abuse-detection
    hint is also present. Permission-denied 403s fail fast. HTTP 502, 503, and
    504 are retried; mutations call ``run(retry=False)``, so only reads repeat.
    """
    lower = stderr.lower()
    return any(hint in lower for hint in RETRY_HINTS) or bool(SERVER_ERROR_RE.search(stderr))


def parse_retry_after(text: str) -> int | None:
    """Return Retry-After seconds from CLI output, capped, or None."""
    match = RETRY_AFTER_RE.search(text)
    if not match:
        return None
    return min(int(match.group(1)), RETRY_AFTER_CAP_SECONDS)


def retry_sleep_seconds(attempt: int, output: str) -> float:
    """Seconds to wait before the next retry."""
    after = parse_retry_after(output)
    if after is not None:
        return float(after)
    return float(RETRY_SLEEP_SECONDS * attempt)
