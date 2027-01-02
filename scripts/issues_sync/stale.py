# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Tell whether an existing issue differs from its manifest entry (GS-SYNCSTALE-001)."""

from __future__ import annotations

from typing import Any

from issues_sync.checkboxes import preserve_checks
from issues_sync.labels import MANAGED_LABELS


def _normal(text: str) -> str:
    """Return ``text`` with Unix line ends and no trailing blank space.

    Args:
        text (str): An issue body.

    Returns:
        str: The body as compared.
    """
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()


def _labels_differ(item: dict[str, Any], labels: list[str]) -> bool:
    """Return whether the sync would add or remove a managed label.

    Args:
        item (dict[str, Any]): The issue as GitHub returns it.
        labels (list[str]): The labels of the manifest entry.

    Returns:
        bool: True when ``gh issue edit`` would change a label.
    """
    current = {str(label.get("name")) for label in item.get("labels") or []}
    desired = set(labels)
    return bool(desired - current or (current & MANAGED_LABELS) - desired)


def _body_differs(item: dict[str, Any], body: str) -> bool:
    """Return whether the rendered body, with the issue's checked boxes kept, differs.

    Args:
        item (dict[str, Any]): The issue as GitHub returns it.
        body (str): The rendered body.

    Returns:
        bool: True when ``--update`` would write another body.
    """
    current = _normal(str(item.get("body") or ""))
    return _normal(preserve_checks(body, current)) != current


def _milestone_differs(item: dict[str, Any], milestone: str | None) -> bool:
    """Return whether the entry names a milestone that the issue does not have.

    Args:
        item (dict[str, Any]): The issue as GitHub returns it.
        milestone (str | None): The milestone of the entry, if any.

    Returns:
        bool: True when ``--update`` would set the milestone.
    """
    return bool(milestone) and (item.get("milestone") or {}).get("title") != milestone


def differences(
    item: dict[str, Any] | None,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
) -> list[str]:
    """Return the fields that an update would change: title, body, labels, milestone.

    Checked boxes of the issue count as kept, as ``--update`` keeps them.

    Args:
        item (dict[str, Any] | None): The issue from the index, or None when it is unknown.
        title (str): The rendered title.
        body (str): The rendered body.
        labels (list[str]): The rendered labels.
        milestone (str | None): The milestone of the entry, if any.

    Returns:
        list[str]: The fields that differ; every field when the issue is unknown.
    """
    if item is None:
        return ["title", "body", "labels", "milestone"]
    checks = {
        "title": str(item.get("title") or "") != title,
        "body": _body_differs(item, body),
        "labels": _labels_differ(item, labels),
        "milestone": _milestone_differs(item, milestone),
    }
    return [field for field, differs in checks.items() if differs]
