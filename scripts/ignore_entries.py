"""Read the entries of a Trivy YAML ignore file without a YAML package.

The ignore check runs on the Python of the runner, which has no YAML package.
This reader knows block lists under a section, with the keys of an entry in any
order. It reports each line of another form, so that no ignore is skipped in
silence (CI-035).
"""

from __future__ import annotations

import re

# A section such as "vulnerabilities:", with an empty list or a comment.
SECTION_RE = re.compile(r"""^["']?[\w-]+["']?:\s*(?:\[\s*\]\s*)?(?:#.*)?$""")


def _kind(raw: str, level: int | None) -> str:
    """Return what a line is: blank, section, item, part of an item, or unknown.

    Args:
        raw: One line of the file.
        level: Indent of the items of this section, or None before the first one.
    """
    body = raw.strip()
    if body in {"", "---"} or body.startswith("#"):
        return "blank"
    indent = len(raw) - len(raw.lstrip())
    if f"{body} ".startswith("- "):
        return "item" if level in {None, indent} else "part"
    if indent == 0:
        return "section" if SECTION_RE.match(raw) else "unknown"
    return "unknown" if level is None else "part"


def read_entries(text: str) -> tuple[list[str], list[str]]:
    """Return the text of each ignore entry, and the lines that this reader does not know."""
    entries: list[str] = []
    unknown: list[str] = []
    level = None
    for raw in text.splitlines():
        kind = _kind(raw, level)
        if kind == "section":
            level = None
        elif kind == "item":
            level = len(raw) - len(raw.lstrip())
            entries.append(raw.replace("-", " ", 1))
        elif kind == "part":
            entries[-1] += f"\n{raw}"
        elif kind == "unknown":
            unknown.append(raw.strip())
    return entries, unknown
