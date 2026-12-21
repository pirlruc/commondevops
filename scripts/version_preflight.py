#!/usr/bin/env python3
"""Stop a release before its first side effect (REL-VER-003, REL-PUB-001).

Each source line names one place that holds the version: ``file#key.path`` for
JSON and TOML, or ``file|pattern`` with one group for any text. Without a tag the
sources are compared with each other. With a tag they have to match it, and a
GitHub Release for the tag must not exist yet.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path


def _by_key(path: Path, key: str) -> str:
    """Return a value from a JSON or TOML file."""
    text = path.read_text(encoding="utf-8")
    value = tomllib.loads(text) if path.suffix == ".toml" else json.loads(text)
    for part in key.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    if isinstance(value, str):
        return value
    raise ValueError(f"{path} has no text at {key}")


def _by_pattern(path: Path, pattern: str) -> str:
    """Return the group of the first match in a text file."""
    compiled = re.compile(pattern, re.MULTILINE)
    if compiled.groups != 1:
        raise ValueError(f"{path}: the pattern needs exactly one group")
    found = compiled.search(path.read_text(encoding="utf-8"))
    if not found or not found.group(1):
        raise ValueError(f"{path}: the pattern matches nothing")
    return found.group(1)


def read_version(root: Path, source: str) -> str:
    """Return the version of one source line, without a leading ``v``.

    Args:
        root: Repository root.
        source: ``file#key.path`` or ``file|pattern``.

    Raises:
        ValueError: The line, the file, or the value is wrong.
    """
    split = re.fullmatch(r"([^#|]+)([#|])(.+)", source)
    if not split:
        raise ValueError(f"'{source}' is not file#key or file|pattern")
    path = root / split.group(1).strip()
    if not path.is_file():
        raise ValueError(f"{split.group(1)} does not exist")
    read = _by_key if split.group(2) == "#" else _by_pattern
    return read(path, split.group(3).strip()).removeprefix("v")


def compare(versions: dict[str, str], tag: str) -> list[str]:
    """Return one line for each source that differs.

    Args:
        versions: Version by source line.
        tag: The tag, or empty to compare the sources with the first one.
    """
    expected = tag.removeprefix("v") or next(iter(versions.values()))
    against = f"tag {tag}" if tag else next(iter(versions))
    return [f"{name} has {found}, and {against} has {expected}" for name, found in versions.items() if found != expected]


def release_exists(repository: str, tag: str) -> bool:
    """Return whether GitHub has a release for the tag. A draft is not visible.

    Raises:
        RuntimeError: GitHub gave another answer than found or not found.
    """
    command = ["gh", "api", f"repos/{repository}/releases/tags/{tag}", "--jq", ".html_url"]
    done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)
    if done.returncode and "HTTP 404" not in done.stderr:
        raise RuntimeError(f"cannot read the release {tag}: {done.stderr.strip()}")
    return done.returncode == 0


def find_problems(root: Path, lines: list[str], tag: str, repository: str) -> list[str]:
    """Compare the sources and look for the release.

    Args:
        root: Repository root.
        lines: Source lines.
        tag: Release tag, or empty.
        repository: ``owner/name``, or empty to accept an existing release.

    Raises:
        ValueError: There is nothing to compare, or a source cannot be read.
    """
    if len(lines) < (1 if tag else 2):
        raise ValueError("name one source for a tag, and two sources without one")
    versions = {line: read_version(root, line) for line in lines}
    problems = compare(versions, tag)
    if tag and repository and release_exists(repository, tag):
        problems.append(f"release {tag} exists already. Set allow_existing_release to add to it")
    print(*(f"{found}: {name}" for name, found in versions.items()), sep="\n")
    return problems


def main(argv: list[str]) -> int:
    """Check the sources and the release."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--sources", required=True, help="One source per line")
    parser.add_argument("--tag", default="")
    parser.add_argument("--repository", default="", help="owner/name. Checks the release of the tag")
    options = parser.parse_args(argv)
    lines = [line.strip() for line in options.sources.splitlines() if line.strip()]
    try:
        problems = find_problems(options.root, lines, options.tag, options.repository)
    except (ValueError, RuntimeError, re.error) as error:
        problems = [str(error)]
    for problem in problems:
        print(f"::error::{problem}")
    if not problems:
        print(f"the version is the same in {len(lines)} sources{f' and tag {options.tag}' if options.tag else ''}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
