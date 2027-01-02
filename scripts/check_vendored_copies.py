#!/usr/bin/env python3
"""Fail when a vendored script differs from its source at the caller's pin (CI-034).

A copy names its source in one of its first lines::

    # Vendored from pirlruc/<repo>@<tag> (<commit>).

The commit has to be the one that the caller pins of that repository, in a
workflow or as a submodule gitlink, and the rest of the file has to equal the same
path at that commit. A path after the commit names another place in the source. A
copy of a repository that nothing pins is listed and not compared, because nothing
says which version is right.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from check_nested_pins import pins_in

_HEADER = re.compile(r"^# Vendored from ([\w.-]+/[\w.-]+)@([\w.-]+?)(?: \(([0-9a-f]{40})\))?(?:\.| (\S+/\S+))?$")
_FIRST_LINES = 3
_GITHUB_URL = re.compile(r"(?:https://github\.com/|(?:ssh://)?git@github\.com[:/])([\w.-]+/[\w.-]+?)(?:\.git)?/?")
_GITLINK = "160000"
Fetch = Callable[[str, str, str], str]


class Copy(NamedTuple):
    """One vendored file and what its header says."""

    path: str
    repository: str
    tag: str
    commit: str
    source: str
    body: str


def read_copy(root: Path, path: Path) -> Copy | None:
    """Return the vendored file at ``path``, or None when it has no such header.

    Args:
        root: Checkout of the caller.
        path: File to read.
    """
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    name = path.relative_to(root).as_posix()
    for index, line in enumerate(lines[:_FIRST_LINES]):
        if found := _HEADER.match(line.rstrip("\n")):
            repository, tag, commit, source = found.groups()
            body = "".join([*lines[:index], *lines[index + 1:]])
            return Copy(name, repository, tag, commit or "", source or name, body)
    return None


def fetch(repository: str, source: str, commit: str) -> str:
    """Return a file of another repository at one commit."""
    url = f"repos/{repository}/contents/{source}?ref={commit}"
    command = ["gh", "api", "-H", "Accept: application/vnd.github.raw+json", url]
    return subprocess.run(command, capture_output=True, text=True, check=True, timeout=60).stdout


def judge(copy: Copy, pins: set[str], read: Fetch) -> str:
    """Return what is wrong with one copy, or an empty string.

    Args:
        copy: The vendored file.
        pins: Commits that the caller pins of the source repository.
        read: Reads the source.
    """
    if copy.commit not in pins:
        pinned = ", ".join(sorted(pin[:12] for pin in pins))
        return f"is {copy.repository}@{copy.tag} ({copy.commit[:12] or 'no commit'}), and the workflows and submodules pin {pinned}"
    try:
        same = read(copy.repository, copy.source, copy.commit) == copy.body
    except subprocess.CalledProcessError as error:
        return f"cannot be compared with {copy.source} at {copy.commit[:12]}: {error.stderr.strip()}"
    return "" if same else f"differs from {copy.source} at {copy.repository}@{copy.tag}"


def caller_pins(root: Path) -> dict[str, set[str]]:
    """Return the commits that the workflows of the caller pin, by repository."""
    pins: dict[str, set[str]] = {}
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        for repository, commit in pins_in(path.read_text(encoding="utf-8")):
            pins.setdefault(repository, set()).add(commit)
    return pins


def _git(root: Path, *args: str) -> str:
    """Return the output of git in the caller."""
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True, timeout=60).stdout


def _submodules(root: Path) -> list[dict[str, str]]:
    """Return ``path`` and ``url`` of each section of ``.gitmodules``."""
    if not (root / ".gitmodules").is_file():
        return []
    sections: dict[str, dict[str, str]] = {}
    for line in _git(root, "config", "--file", ".gitmodules", "--list").splitlines():
        key, _, value = line.partition("=")
        section, _, field = key.rpartition(".")
        sections.setdefault(section, {})[field] = value
    return list(sections.values())


def submodule_pins(root: Path) -> dict[str, set[str]]:
    """Return the gitlink commits of the GitHub submodules, by repository."""
    pins: dict[str, set[str]] = {}
    for section in _submodules(root):
        address = _GITHUB_URL.fullmatch(section.get("url", ""))
        entry = _git(root, "ls-tree", "HEAD", "--", section.get("path", "")).split() if address else []
        if address and entry[:1] == [_GITLINK]:
            pins.setdefault(address.group(1), set()).add(entry[2])
    return pins


def compare(copies: list[Copy], pins: dict[str, set[str]], read: Fetch) -> list[str]:
    """Return one error for each copy that is not the file that the caller pins."""
    found = [(copy.path, judge(copy, pins[copy.repository], read)) for copy in copies]
    return [f"::error file={path}::{problem} (CI-034)" for path, problem in found if problem]


def copies_in(root: Path, folder: str) -> list[Copy]:
    """Return the vendored scripts of one folder and its sub-folders."""
    files = sorted(path for path in (root / folder).rglob("*") if path.suffix in (".py", ".sh") and path.is_file())
    return [copy for path in files if (copy := read_copy(root, path))]


def main(argv: list[str], read: Fetch = fetch) -> int:
    """Check every file below the folder."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--folder", default="scripts")
    options = parser.parse_args(argv)
    copies = copies_in(options.root.resolve(), options.folder)
    pins = caller_pins(options.root)
    for repository, commits in submodule_pins(options.root).items():
        pins.setdefault(repository, set()).update(commits)
    known = [copy for copy in copies if copy.repository in pins]
    for copy in copies:
        if copy not in known:
            print(f"not compared: {copy.path} is {copy.repository}@{copy.tag}, and no workflow or submodule pins that repository")
    errors = compare(known, pins, read)
    print("\n".join(errors or [f"vendored copies ok ({len(known)} compared, {len(copies) - len(known)} listed)"]))
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
