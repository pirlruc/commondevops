# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Paginated GitHub issue index keyed by Epic/Task code."""

from __future__ import annotations

import re
from typing import Any

from issues_sync.process import gh_json

_issue_index_cache: dict[str, dict[tuple[str, str], list[tuple[int, str]]]] = {}
_issue_state_cache: dict[str, dict[int, str]] = {}
_open_issues_cache: dict[str, list[tuple[int, str]]] = {}


class DuplicateOpenIdError(RuntimeError):
    """Raised when two open GitHub issues share one Epic or Task id."""


def _issue_code_from_title(title: str, kind: str) -> str | None:
    """Return the [CODE] from a title like 'Epic: [GS-001] …', or None."""
    prefix = f"{kind}:"
    if not title.startswith(prefix):
        return None
    match = re.search(r"\[([^\]]+)\]", title)
    return match.group(1) if match else None


def _index_item(
    index: dict[tuple[str, str], list[tuple[int, str]]],
    states: dict[int, str],
    open_issues: list[tuple[int, str]],
    item: dict[str, Any],
) -> None:
    """Add one GitHub issue to the Epic/Task code index."""
    if item.get("pull_request") is not None:
        return
    number = int(item["number"])
    state = str(item.get("state") or "")
    title = item.get("title") or ""
    states[number] = state
    if state == "open":
        open_issues.append((number, title))
    for kind in ("Epic", "Task"):
        code = _issue_code_from_title(title, kind)
        if code:
            index.setdefault((kind, code), []).append((number, state))


def load_issue_index(repo: str) -> dict[tuple[str, str], list[tuple[int, str]]]:
    """Fetch all issues once (paginated) and index Epic/Task codes."""
    if repo in _issue_index_cache:
        return _issue_index_cache[repo]
    issues = gh_json(["api", f"repos/{repo}/issues?state=all&per_page=100", "--paginate"])
    index: dict[tuple[str, str], list[tuple[int, str]]] = {}
    states: dict[int, str] = {}
    open_issues: list[tuple[int, str]] = []
    for item in issues or []:
        _index_item(index, states, open_issues, item)
    _issue_index_cache[repo] = index
    _issue_state_cache[repo] = states
    _open_issues_cache[repo] = open_issues
    return index


def _select_issue(kind: str, code: str, entries: list[tuple[int, str]]) -> int:
    """Pick the single open issue, or the lowest closed number when none are open."""
    open_nums = [number for number, state in entries if state == "open"]
    if len(open_nums) > 1:
        joined = ", ".join(f"#{number}" for number in open_nums)
        raise DuplicateOpenIdError(f"multiple open {kind} issues share [{code}]: {joined}")
    if len(open_nums) == 1:
        return open_nums[0]
    return min(number for number, _state in entries)


def find_issue_by_code(repo: str, code: str, kind: str) -> int | None:
    """Return the issue number for Epic/Task [code], using the cached full index.

    Closed duplicates are ignored. Two open issues with the same id fail closed.
    """
    entries = load_issue_index(repo).get((kind, code))
    if not entries:
        return None
    return _select_issue(kind, code, entries)


def get_issue_state(repo: str, number: int) -> str | None:
    """Return GitHub ``state`` for ``number`` from the cached index, or None."""
    load_issue_index(repo)
    return _issue_state_cache.get(repo, {}).get(number)


def open_issue_titles(repo: str) -> list[tuple[int, str]]:
    """Return ``(number, title)`` for every open issue, pull requests excluded."""
    load_issue_index(repo)
    return list(_open_issues_cache.get(repo, []))
