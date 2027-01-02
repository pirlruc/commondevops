#!/usr/bin/env python3
"""Compare the pins of other workflow repositories with their newest release (CI-070).

A ``uses`` or ``scripts_ref`` pin of a configured repository is current when it
is the commit of the newest release. An older pin fails once that release is
``--max-days`` old. A pin that no release tag names fails too.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

import yaml

_USES = re.compile(r"([\w.-]+/[\w.-]+)/\.github/\S+@([0-9a-f]{40})")
_SHA = re.compile(r"[0-9a-f]{40}")


class Release(NamedTuple):
    """The newest release of one repository, and every tag by commit."""

    tag: str
    sha: str
    published: datetime
    tags: dict[str, str]


def gh_json(*args: str) -> Any:
    """Return the parsed output of one ``gh api`` call."""
    return json.loads(subprocess.check_output(["gh", "api", *args], text=True, timeout=60))


def _mappings(workflow: Any) -> Iterator[dict[str, Any]]:
    """Yield each job of a workflow and each step of a job."""
    jobs = workflow.get("jobs") if isinstance(workflow, dict) else None
    for job in jobs.values() if isinstance(jobs, dict) else ():
        if isinstance(job, dict):
            yield job
            yield from (step for step in job.get("steps") or () if isinstance(step, dict))


def pins_in(text: str) -> set[tuple[str, str]]:
    """Return the ``(repository, commit)`` pins of one workflow file.

    Args:
        text: Content of the file.

    Returns:
        Each pin once. A ``scripts_ref`` belongs to the ``uses`` of its own job
        or step, so one of a local ``./`` call belongs to no repository.

    Raises:
        ValueError: The file is not YAML.
    """
    try:
        workflow = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ValueError(f"not YAML: {error}") from error
    found: set[tuple[str, str]] = set()
    for item in _mappings(workflow):
        uses = _USES.fullmatch(str(item.get("uses", "")))
        if not uses:
            continue
        repository = uses.group(1)
        found.add((repository, uses.group(2)))
        given = item.get("with")
        ref = str(given.get("scripts_ref", "")) if isinstance(given, dict) else ""
        if _SHA.fullmatch(ref):
            found.add((repository, ref))
    return found


def newest_release(repository: str) -> Release:
    """Read the newest release and the tags of a repository."""
    latest = gh_json(f"repos/{repository}/releases/latest")
    pages = gh_json("--paginate", "--slurp", f"repos/{repository}/tags?per_page=100")
    tags = {item["name"]: item["commit"]["sha"] for page in pages for item in page}
    published = datetime.fromisoformat(latest["published_at"])
    by_commit = {sha: name for name, sha in reversed(tags.items())}
    return Release(latest["tag_name"], tags[latest["tag_name"]], published, by_commit)


def fixes_between(repository: str, old: str, new: str) -> list[str]:
    """Return the subjects of the ``fix`` commits between two commits."""
    data = gh_json(f"repos/{repository}/compare/{old}...{new}")
    subjects = [item["commit"]["message"].splitlines()[0] for item in data["commits"]]
    return [subject for subject in subjects if re.match(r"fix(\(.*\))?!?:", subject)]


def judge(repository: str, sha: str, release: Release, age: int, max_days: int) -> tuple[bool, str]:
    """Return ``(failed, line)`` for one pin.

    Args:
        repository: Pinned repository.
        sha: Pinned commit.
        release: Newest release of that repository.
        age: Days since that release.
        max_days: Days a pin may stay behind.

    Returns:
        Whether the pin fails, and the line to print.
    """
    short = f"{repository}@{sha[:12]}"
    if sha == release.sha:
        return False, f"{short} is {release.tag}, the newest release"
    if sha not in release.tags:
        return True, f"{short} has no release tag. The newest release is {release.tag}"
    fixes = fixes_between(repository, sha, release.sha)
    change = f"with {len(fixes)} fixes, such as '{fixes[0]}'" if fixes else "without a fix"
    line = f"{short} is {release.tags[sha]}. {release.tag} is {age} days old, {change}"
    return age > max_days, line


def _arguments(argv: list[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--repos", required=True, help="Space-separated owner/name list")
    parser.add_argument("--max-days", type=int, default=14)
    return parser.parse_args(argv)


def read_pins(folder: Path, wanted: set[str]) -> set[tuple[str, str]]:
    """Return the pins of the wanted repositories in a workflow folder.

    Args:
        folder: ``.github/workflows`` of the caller.
        wanted: Repositories to compare.

    Returns:
        Each pin once.

    Raises:
        ValueError: A file is not YAML, or one of the repositories has no pin, so
            the check would compare nothing.
    """
    found: set[tuple[str, str]] = set()
    for path in sorted(folder.glob("*.y*ml")):
        try:
            found |= pins_in(path.read_text("utf-8"))
        except ValueError as error:
            raise ValueError(f"{path.name}: {error}") from error
    if unused := wanted - {repository for repository, _ in found}:
        raise ValueError(f"no pin of {', '.join(sorted(unused))} in {folder}")
    return {pin for pin in found if pin[0] in wanted}


def main(argv: list[str]) -> int:
    """Check every workflow under the root."""
    options = _arguments(argv)
    wanted = set(options.repos.split())
    try:
        pins = read_pins(options.root / ".github" / "workflows", wanted)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    releases = {repository: newest_release(repository) for repository in wanted}
    failed = False
    for repository, sha in sorted(pins):
        release = releases[repository]
        age = (datetime.now(UTC) - release.published).days
        bad, line = judge(repository, sha, release, age, options.max_days)
        failed = failed or bad
        print(f"{'error' if bad else 'ok'}: {line}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
