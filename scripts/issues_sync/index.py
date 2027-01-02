# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Paginated GitHub issue index keyed by Epic/Task code."""

from __future__ import annotations

import re
from typing import Any

from issues_sync.process import gh_json

_issue_index_cache: dict[str, dict[tuple[str, str], list[tuple[int, str]]]] = {}
_issue_state_cache: dict[str, dict[int, str]] = {}
_open_issues_cache: dict[str, list[tuple[int, str]]] = {}
_issue_items_cache: dict[str, dict[int, dict[str, Any]]] = {}
_comments_cache: dict[str, list[tuple[int, str]]] = {}


def forget_issue_index(repo: str) -> None:
    """Drop the cached index of ``repo``, so the next read sees the writes of a past run."""
    for cache in (_issue_index_cache, _issue_state_cache, _open_issues_cache, _issue_items_cache):
        cache.pop(repo, None)
    _comments_cache.pop(repo, None)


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
    items: dict[int, dict[str, Any]] = {}
    for item in issues or []:
        _index_item(index, states, open_issues, item)
        if item.get("pull_request") is None:
            items[int(item["number"])] = item
    _issue_index_cache[repo] = index
    _issue_items_cache[repo] = items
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


def issue_item(repo: str, number: int) -> dict[str, Any] | None:
    """Return the issue as the index read it, or None when the index does not have it."""
    load_issue_index(repo)
    return _issue_items_cache.get(repo, {}).get(number)


def indexed_parent(repo: str, number: int) -> int | None:
    """Return the parent that the issue list names for ``number``, in this repository.

    None means that the list names none: the issue has no parent, was created in this run,
    or has a parent elsewhere. The caller then asks GraphQL.
    """
    url = str((issue_item(repo, number) or {}).get("parent_issue_url") or "")
    match = re.search(rf"/repos/{re.escape(repo)}/issues/(\d+)$", url, re.IGNORECASE)
    return int(match.group(1)) if match else None


def listed_comments(repo: str, number: int) -> list[str]:
    """Return the comment bodies of ``number`` from one listing of the repository's comments.

    For a preview. A write reads the comments of its issue again.
    """
    if repo not in _comments_cache:
        url = f"repos/{repo}/issues/comments?per_page=100"
        _comments_cache[repo] = [
            (int(str(item["issue_url"]).rsplit("/", 1)[1]), str(item.get("body") or ""))
            for item in gh_json(["api", url, "--paginate"]) or []
        ]
    return [body for owner, body in _comments_cache[repo] if owner == number]


def get_issue_state(repo: str, number: int) -> str | None:
    """Return GitHub ``state`` for ``number`` from the cached index, or None."""
    load_issue_index(repo)
    return _issue_state_cache.get(repo, {}).get(number)


def open_issue_titles(repo: str) -> list[tuple[int, str]]:
    """Return ``(number, title)`` for every open issue, pull requests excluded."""
    load_issue_index(repo)
    return list(_open_issues_cache.get(repo, []))
