"""Read the end of life of a release line from https://endoflife.date."""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import time
from typing import Any

URL = "https://endoflife.date/api/{}.json"
# The service says only "true" for some lines that ended.
NO_DATE = dt.date.min
_PRODUCT = re.compile(r"[a-z0-9][a-z0-9.+-]*")
_WAITS = (0, 5, 15)


def _get(product: str) -> tuple[int, str]:
    """Return the status and the text of one request. A redirect is not followed.

    Raises:
        subprocess.CalledProcessError: No answer came.
    """
    command = ["curl", "-sS", "--proto", "=https", "--max-time", "30", "-w", "\n%{http_code}", URL.format(product)]
    done = subprocess.run(command, capture_output=True, text=True, check=True)
    text, _, status = done.stdout.rpartition("\n")
    return int(status), text


def fetch(product: str) -> Any:
    """Return the table of one product. A failed connection or a server error is tried again.

    Raises:
        ValueError: The name is not one of the service, or the answer is not JSON.
        OSError: The service did not answer.
    """
    if not _PRODUCT.fullmatch(product):
        raise ValueError(f"'{product}' is not a product name")
    failure = ""
    for wait in _WAITS:
        time.sleep(wait)
        try:
            status, text = _get(product)
        except subprocess.CalledProcessError as error:
            failure = error.stderr.strip()
            continue
        if status == 200:
            return json.loads(text)
        if 300 <= status < 500 and status != 429:
            raise ValueError(f"endoflife.date has no product '{product}' (status {status})")
        failure = f"status {status}"
    raise OSError(f"endoflife.date did not answer: {failure}")


def lines_of(table: Any) -> dict[str, Any]:
    """Return the end of life of each release line, as the service writes it.

    Raises:
        ValueError: The answer has another format.
    """
    if not isinstance(table, list) or not all(isinstance(row, dict) for row in table):
        raise ValueError("the answer of endoflife.date is not a table")
    return {str(row.get("cycle")): row.get("eol") for row in table}


def cycle_of(version: str, lines: dict[str, Any]) -> str:
    """Return the longest release line that a version belongs to: 22.11.0 is in 22.

    Raises:
        ValueError: No line has it.
    """
    parts = version.split(".")
    names = [".".join(parts[:size]) for size in range(len(parts), 0, -1)]
    found = next((name for name in names if name in lines), "")
    if not found:
        raise ValueError(f"endoflife.date does not know version {version}")
    return found


def end_of(cycle: str, lines: dict[str, Any]) -> dt.date | None:
    """Return the last day of a line, ``NO_DATE`` when it ended without one, or None when no end is planned.

    Raises:
        ValueError: The value is not a date.
    """
    end = lines[cycle]
    if isinstance(end, bool):
        return NO_DATE if end else None
    try:
        return dt.date.fromisoformat(str(end))
    except ValueError as error:
        raise ValueError(f"version {cycle} has the end of life '{end}', which is not a date") from error


def text_of(end: dt.date | None) -> str:
    """Return the end of life of a line for the log."""
    names = {None: "not planned", NO_DATE: "has passed, without a date"}
    return names.get(end, str(end))
