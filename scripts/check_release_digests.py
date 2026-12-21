#!/usr/bin/env python3
"""Fail when a pin of an image this repository published is not the newest (CI-062).

The digest tables in the GitHub releases name the published images. For each
image, the newest release that lists it is current. A pin at another tag or
digest is drift. A bare ``image@sha256`` pin is compared by digest. Images that
no release lists are ignored.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

RELEASE_LIMIT = "30"
ROW = re.compile(r"ghcr\.io/pirlruc/([a-z0-9-]+):([0-9][0-9A-Za-z.\-]*)")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
PIN = re.compile(
    r"ghcr\.io/pirlruc/([a-z0-9-]+)(?::([0-9][0-9A-Za-z.\-]*))?@(sha256:[0-9a-f]{64})"
)
# A local script can hold a default digest too, so scripts/ is read as well.
PINNED_FILES = (".github/workflows/*.yml", "scripts/*.sh")

Published = dict[str, tuple[set[str], set[str]]]


def version_of(tag: str) -> str:
    """6.8.0-debian and 6.8.0-alpine are the same publish as 6.8.0."""
    return tag.split("-", 1)[0]


def _gh(root: Path, *args: str) -> str:
    """Return the stdout of one gh call in the repository."""
    return subprocess.check_output(["gh", *args], text=True, cwd=root)


def release_bodies(root: Path) -> list[str]:
    """Return the bodies of the published releases, newest first."""
    raw = _gh(root, "release", "list", "--limit", RELEASE_LIMIT, "--json", "tagName,isDraft")
    return [
        _gh(root, "release", "view", item["tagName"], "--json", "body", "-q", ".body")
        for item in json.loads(raw)
        if not item.get("isDraft")
    ]


def images_in(body: str) -> Published:
    """Map each image in one release to its versions and digests."""
    found: Published = {}
    for line in body.splitlines():
        for name, tag in ROW.findall(line):
            versions, digests = found.setdefault(name, (set(), set()))
            versions.add(version_of(tag))
            digests.update(DIGEST.findall(line))
    return found


def newest_images(bodies: list[str]) -> Published:
    """Keep the newest release that has a digest row for each image."""
    newest: Published = {}
    for body in bodies:
        for name, entry in images_in(body).items():
            if entry[1]:
                newest.setdefault(name, entry)
    return newest


def pin_problem(match: re.Match[str], published: Published) -> str | None:
    """Return why one pin is stale, or None."""
    name, tag, digest = match.groups()
    if name not in published:
        return None
    versions, digests = published[name]
    if digest in digests and (not tag or version_of(tag) in versions):
        return None
    pin = f"{name}:{tag}@{digest[:19]}" if tag else f"{name}@{digest[:19]}"
    return f"{pin} is not in the newest image release ({', '.join(sorted(versions))})"


def stale_pins(root: Path, published: Published) -> tuple[int, list[str]]:
    """Return the number of compared pins and the problems."""
    compared = 0
    problems: list[str] = []
    for pattern in PINNED_FILES:
        for path in sorted(root.glob(pattern)):
            for match in PIN.finditer(path.read_text(encoding="utf-8")):
                compared += match.group(1) in published
                problem = pin_problem(match, published)
                if problem:
                    problems.append(f"{path.relative_to(root)}: {problem}")
    return compared, problems


def main(argv: list[str]) -> int:
    """Compare the pins in a repository with its own releases."""
    root = Path(argv[1] if len(argv) > 1 else ".")
    published = newest_images(release_bodies(root))
    if not published:
        print("no release lists a ghcr.io image; nothing to compare")
        return 0
    compared, problems = stale_pins(root, published)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"{compared} published image pins match ({', '.join(sorted(published))})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
