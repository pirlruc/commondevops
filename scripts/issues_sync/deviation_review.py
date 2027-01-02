# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Review-date checks for docs/guardrail-deviations.yml (S6, PY-TEST-007).

Every guardrail deviation entry carries a `review:` ISO-8601 date. Past-due
reviews fail closed so expired deviations cannot linger unnoticed across
releases. The comparison date is injectable via `today` for hermetic tests.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import yaml


def load_deviation_entries(path: Path) -> list[dict[str, Any]]:
    """Return mapping entries from ``deviations`` in ``path``, or an empty list.

    Missing files are valid (no deviations recorded) and return an empty list.
    """
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [entry for entry in (data.get("deviations") or []) if isinstance(entry, dict)]


def _parse_review_date(raw: object) -> dt.date | None:
    """Parse a YAML date, datetime, or ISO-8601 date string into ``datetime.date``.

    Returns None when the value is absent, of an unsupported type, or malformed.
    """
    if isinstance(raw, dt.datetime):
        return raw.date()
    if isinstance(raw, dt.date):
        return raw
    if isinstance(raw, str):
        try:
            return dt.date.fromisoformat(raw.strip())
        except ValueError:
            return None
    return None


def check_review_dates(
    deviations_path: Path,
    *,
    today: dt.date | None = None,
) -> list[str]:
    """Fail when any deviation has an invalid or past-due ``review`` date.

    Pass ``today`` in unit tests to keep checks deterministic (PY-TEST-007).
    """
    # The tracker compares review dates in UTC; so does this check (CI-067, GS-BUG-08).
    cutoff = today or dt.datetime.now(dt.UTC).date()
    errors: list[str] = []
    for entry in load_deviation_entries(deviations_path):
        gid = str(entry.get("id") or "<no id>")
        parsed = _parse_review_date(entry.get("review"))
        if parsed is None:
            errors.append(f"deviation {gid} has missing or invalid review date")
        elif parsed < cutoff:
            errors.append(
                f"deviation {gid} review date {parsed.isoformat()} is past due "
                f"(before {cutoff.isoformat()})"
            )
    return errors
