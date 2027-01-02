#!/usr/bin/env python3
"""Fail when a vendored threshold differs from the pinned guardrails pack.

Every key of every ``scripts/<pack>.profile.thresholds.yml`` is compared with
``docs/guardrails/<pack>/profile.thresholds.yml``, lists included. A key the
pack does not have fails unless the caller names it with ``--extra``. A named key
that the pack defines is compared like any other. A run that compares nothing
fails (CI-035).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from suppression_parse import parse_gates

SUFFIX = ".profile.thresholds.yml"


def compare(name: str, vendored: str, pack: str, extra: set[str]) -> tuple[int, list[str]]:
    """Return the number of compared keys and the problems for one pack."""
    upstream = parse_gates(pack)
    compared = 0
    problems: list[str] = []
    for key, value in parse_gates(vendored).items():
        # An empty value in the pack defines nothing, so the extra key can fill it.
        if key in extra and not upstream.get(key):
            continue
        if key not in upstream:
            problems.append(f"{name}: {key} is not in the pinned pack. Remove it, or name it as an extra key")
            continue
        compared += 1
        if value != upstream[key]:
            problems.append(f"{name}: {key} is {list(value)}, the pinned pack has {list(upstream[key])}")
    return compared, problems


def check_repository(root: Path, vendored_dir: str, extra: set[str]) -> tuple[int, list[str]]:
    """Compare every vendored profile under ``root / vendored_dir``."""
    compared = 0
    problems: list[str] = []
    for path in sorted((root / vendored_dir).glob(f"*{SUFFIX}")):
        pack = root / "docs" / "guardrails" / path.name.removesuffix(SUFFIX) / "profile.thresholds.yml"
        if not pack.is_file():
            problems.append(f"{path.name}: {pack.relative_to(root)} does not exist")
            continue
        count, found = compare(
            path.name, path.read_text(encoding="utf-8"), pack.read_text(encoding="utf-8"), extra
        )
        compared += count
        problems.extend(found)
    if not compared and not problems:
        problems.append(f"no threshold was compared. {vendored_dir}/*{SUFFIX} has no key of a pack")
    return compared, problems


def main(argv: list[str] | None = None) -> int:
    """Compare the vendored thresholds of one repository."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--vendored-dir", default="scripts")
    parser.add_argument("--extra", default="", help="Space-separated keys the pack does not define")
    args = parser.parse_args(argv)
    compared, problems = check_repository(args.root, args.vendored_dir, set(args.extra.split()))
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"{compared} vendored thresholds match docs/guardrails")
    return 0


if __name__ == "__main__":
    sys.exit(main())
