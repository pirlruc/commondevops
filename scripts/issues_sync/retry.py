"""Retry policy for GitHub CLI calls."""

from __future__ import annotations

import re

RETRY_ATTEMPTS = 3
RETRY_SLEEP_SECONDS = 2
WRITE_DELAY_SECONDS = 1
RETRY_AFTER_CAP_SECONDS = 60
RETRY_HINTS = ("rate limit", "secondary rate", "abuse detection")
RETRY_AFTER_RE = re.compile(r"retry-after[:\s]+(\d+)", re.IGNORECASE)


def is_retryable(stderr: str) -> bool:
    """Return True when stderr looks like a GitHub rate-limit response.

    HTTP 403 is retried only when a rate-limit / secondary-rate / abuse-detection
    hint is also present. Permission-denied 403s fail fast.
    """
    lower = stderr.lower()
    return any(hint in lower for hint in RETRY_HINTS)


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
