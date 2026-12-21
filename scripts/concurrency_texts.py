"""Compare the concurrency group texts of the reusable workflows of a repository (CI-058)."""

from __future__ import annotations

import re

FORMAT_RE = re.compile(r"format\('([^']*)'(?P<args>[^)]*)\)")
GROUP_RE = re.compile(r"(?m)^concurrency:\n(?:  .*\n)+")
VALUE_RE = re.compile(r"\$\{\{.*?\}\}|\{\d+\}")


def shape(text: str) -> str:
    """Return the call-side group of a reusable workflow with * for each value."""
    found = GROUP_RE.search(text)
    if "workflow_call:" not in text or found is None:
        return ""
    formats = FORMAT_RE.findall(found.group(0))
    group = formats[-1][0] if formats else found.group(0).split("group:", 1)[-1].strip().split("\n")[0]
    return VALUE_RE.sub("*", group).rstrip("-*")


def shared_groups(texts: dict[str, str]) -> list[str]:
    """Return a problem for each group text that two reusable workflows use."""
    owners: dict[str, list[str]] = {}
    for name, text in texts.items():
        if found := shape(text):
            owners.setdefault(found, []).append(name)
    return [
        f"{', '.join(names)}: one group text '{group}', so a caller of both has one cancelled"
        for group, names in owners.items()
        if len(names) > 1
    ]
