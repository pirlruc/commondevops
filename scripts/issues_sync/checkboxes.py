# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Keep checked acceptance and verification boxes across an --update rewrite."""

from __future__ import annotations

import re

_BOX = re.compile(r"^(?P<prefix>- \[)(?P<mark>[ xX])(\] )(?P<text>.+)$", re.MULTILINE)


def preserve_checks(rendered: str, existing: str | None) -> str:
    """Copy ``[x]`` marks from ``existing`` onto matching lines in ``rendered``."""
    if not existing:
        return rendered
    done = {
        match.group("text").strip()
        for match in _BOX.finditer(existing)
        if match.group("mark").lower() == "x"
    }
    if not done:
        return rendered

    def _keep(match: re.Match[str]) -> str:
        text = match.group("text")
        mark = "x" if text.strip() in done else match.group("mark")
        return f"{match.group('prefix')}{mark}] {text}"

    return _BOX.sub(_keep, rendered)
