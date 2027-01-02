"""Git diff helpers and path extraction for suppression checks.

Wraps ``git diff`` / ``git show`` and extracts added, removed, changed, and
deleted repo-relative paths from unified diffs.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from pathlib import Path


def _is_valid_diff_path(path: str) -> bool:
    """Return True when a diff header path refers to a real file.

    Args:
        path: Parsed path from a ``+++`` or ``---`` diff header.

    Returns:
        True when ``path`` is non-empty and not ``/dev/null``.
    """
    return bool(path) and path != "/dev/null"


def _header_path(raw: str) -> str:
    """Return the path of a ``---`` or ``+++`` header without its prefix.

    Git ends a name that holds a space with a TAB, and writes a name with a
    quote, a backslash, or a control character as a C string in quotes.

    Args:
        raw: Header text after the marker.

    Returns:
        Repo-relative path, or ``/dev/null``.
    """
    path = raw.rstrip("\t")
    if len(path) > 1 and path.startswith('"') and path.endswith('"'):
        octets = path[1:-1].encode("utf-8").decode("unicode_escape").encode("latin-1")
        path = octets.decode("utf-8", errors="replace")
    return path.removeprefix("a/").removeprefix("b/")


def _diff_lines(diff: str) -> Iterator[tuple[str, str, str]]:
    """Yield ``(sign, path, text)`` for each file header and each changed line.

    Headers are read only between ``diff --git`` and the first ``@@``. Inside a
    hunk, a line that starts with ``+++ `` or ``--- `` is content.

    Args:
        diff: Unified git diff text.

    Yields:
        ``("---", path, "")``, ``("+++", path, "")``, ``("+", path, text)``, or
        ``("-", path, text)``.
    """
    paths = {"+": "", "-": ""}
    in_hunk = False
    # Only a newline ends a line of a diff. A form feed is part of the content.
    for line in diff.split("\n"):
        line = line.removesuffix("\r")
        if line.startswith("diff --git "):
            paths, in_hunk = {"+": "", "-": ""}, False
        elif line.startswith("@@"):
            in_hunk = True
        elif not in_hunk and line.startswith(("+++ ", "--- ")):
            paths[line[0]] = _header_path(line[4:])
            yield line[:3], paths[line[0]], ""
        elif line[:1] in paths and _is_valid_diff_path(paths[line[0]]):
            yield line[0], paths[line[0]], line[1:]


def added_and_removed(diff: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Return ``(added, removed)`` as ``(path, line)`` pairs.

    Removals keep the ``--- a/`` path. A deleted file (``+++ /dev/null``)
    does not attribute those lines to the previous file.

    Args:
        diff: Unified git diff text.

    Returns:
        Two-tuple of ``(added, removed)`` line pairs.
    """
    lines = list(_diff_lines(diff))
    added = [(path, text) for sign, path, text in lines if sign == "+"]
    removed = [(path, text) for sign, path, text in lines if sign == "-"]
    return added, removed


def deleted_paths(diff: str) -> list[str]:
    """Return paths removed from the tree (``+++ /dev/null``).

    Args:
        diff: Unified git diff text.

    Returns:
        Ordered list of deleted repo-relative paths.
    """
    old = ""
    found: list[str] = []
    for sign, path, _ in _diff_lines(diff):
        if sign == "---":
            old = path
        elif sign == "+++" and path == "/dev/null" and _is_valid_diff_path(old) and old not in found:
            found.append(old)
    return found


def changed_paths(diff: str) -> list[str]:
    """Return paths touched by the diff, omitting deleted paths.

    Args:
        diff: Unified git diff text.

    Returns:
        Ordered list of added or modified repo-relative paths.
    """
    headers = (path for sign, path, _ in _diff_lines(diff) if sign == "+++")
    return list(dict.fromkeys(path for path in headers if _is_valid_diff_path(path)))


def git_show(ref: str, path: str, root: Path) -> str:
    """Return file contents at ``ref``, or ``""`` when absent.

    Args:
        ref: Git ref or commit SHA.
        path: Repo-relative file path.
        root: Repository root directory.

    Returns:
        File contents at ``ref``, or empty string if missing.
    """
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout if result.returncode == 0 else ""


def git_diff(base: str, root: Path) -> str:
    """Return three-dot unified diff from ``base`` to HEAD.

    Args:
        base: Base git ref or commit SHA.
        root: Repository root directory.

    Returns:
        Unified diff stdout text.

    Raises:
        RuntimeError: When ``git diff`` exits non-zero.
    """
    result = subprocess.run(
        ["git", "-c", "core.quotePath=false", "diff", "--unified=0", f"{base}...HEAD"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git diff failed")
    return result.stdout


def _read(root: Path, path: str) -> str:
    """Read UTF-8 text of ``root / path``, returning ``""`` when absent.

    Args:
        root: Repository root directory.
        path: Repo-relative file path.

    Returns:
        UTF-8 file contents, or empty string when missing.
    """
    file = root / path
    return file.read_text(encoding="utf-8") if file.is_file() else ""
