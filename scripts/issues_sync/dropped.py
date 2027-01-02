# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Find the text of an issue body that an ``--update`` would lose (GS-TASKTEXT-001).

The body is rewritten from the manifest, so a line that only GitHub holds would be gone.
A line of a shape that the renderer writes, in its own section, is manifest text: an
edited file, check or reference replaces it. Free text belongs to the manifest only in
the sections that hold a text field, and only while the new body has that section.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

_TEXT_SECTIONS = frozenset(
    {"## Description", "## Overview", "## Decision (Y-statement)", "## Out of Scope"}
)
_CHECK = r"- \[[ xX]\] "
# An earlier renderer listed each Guardrail ID as a bullet; the new body names them in
# ``**Referenced IDs:**``, so such a bullet is manifest text while the new body names its ID.
_OLD_ID = re.compile(r"- `([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)`$")
_GENERATED = {
    "## Instructions": r"\*\*Files:\*\*$|- `.*`$",
    "## Verification": _CHECK,
    "## Epic Acceptance Criteria": _CHECK,
    "## Architecture & Context": r"- \*\*(Target architecture|Modules impacted|source_adr):\*\*",
    "## Guardrails": (
        r"\*\*Referenced IDs:\*\*|\*\*Deviations\*\* |- \*\*Guardrail ID:\*\*|"
        r"  - (Threshold|Org default|Repo value|Why|Owner|Approved by|Review date|Details):"
    ),
}


def _key(line: str) -> str:
    """Return ``line`` without its check mark and with single spaces.

    Args:
        line (str): One line of a body.

    Returns:
        str: The line as compared.
    """
    return " ".join(re.sub(f"^{_CHECK}", "- [ ] ", line.strip()).split())


def _owned(section: str, line: str, headings: set[str]) -> bool:
    """Return whether the manifest wrote ``line``, so a rewrite may replace it.

    Args:
        section (str): The level 2 heading above the line, or an empty string.
        line (str): A line of the current body.
        headings (set[str]): The level 2 headings of the new body.

    Returns:
        bool: True when the line has a shape or a section that the manifest owns.
    """
    if section not in headings:
        return False
    if section in _TEXT_SECTIONS:
        return True
    pattern = _GENERATED.get(section)
    return bool(pattern and re.match(pattern, line))


def _by_section(body: str) -> Iterator[tuple[str, str]]:
    """Yield each line of ``body`` that is not blank, with the level 2 heading above it.

    Args:
        body (str): An issue body.

    Yields:
        tuple[str, str]: The heading, empty before the first one, and the line.
    """
    section = ""
    for line in body.splitlines():
        if line.startswith("## "):
            section = line.rstrip()
        elif line.strip():
            yield section, line


def dropped_lines(current: str, new: str) -> list[str]:
    """Return the lines of ``current`` that writing ``new`` would lose.

    Args:
        current (str): The body on GitHub.
        new (str): The body from the manifest.

    Returns:
        list[str]: The lines, in body order; empty when the update loses no text.
    """
    kept = {_key(line) for line in new.splitlines()}
    headings = {line.rstrip() for line in new.splitlines() if line.startswith("## ")}
    return [
        line.strip()
        for section, line in _by_section(current)
        if _key(line) not in kept
        and not _owned(section, line, headings)
        and not _renamed_id(section, line, new)
    ]


def _renamed_id(section: str, line: str, new: str) -> bool:
    """Return whether ``line`` is an old Guardrail ID bullet whose ID the new body names.

    Args:
        section (str): The level 2 heading above the line.
        line (str): A line of the current body.
        new (str): The body from the manifest.

    Returns:
        bool: True when the rewrite keeps the ID in another form.
    """
    match = _OLD_ID.match(line.strip())
    return bool(section == "## Guardrails" and match and f"`{match.group(1)}`" in new)
