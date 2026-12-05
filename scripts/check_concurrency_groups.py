#!/usr/bin/env python3
"""CI-058. A reusable workflow group names the caller workflow and the ref.

The call-side format is the last format() in the group. A dispatch-only
format that mentions github.workflow does not satisfy the call path.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

FORMAT_RE = re.compile(r"format\('([^']*)'(?P<args>[^)]*)\)")
GROUP_RE = re.compile(r"(?m)^concurrency:\n(?:  .*\n)+")


def call_side(group: str) -> str:
    """Return the format() that runs when the workflow is called."""
    matches = list(FORMAT_RE.finditer(group))
    if not matches:
        return group
    return matches[-1].group(0)


def problems(text: str, name: str) -> list[str]:
    """Return CI-058 problems for one workflow file."""
    if "workflow_call:" not in text:
        return []
    found = GROUP_RE.search(text)
    if found is None:
        return [f"{name}: reusable workflow has no concurrency group"]
    group = found.group(0)
    if "run_id" in group:
        return [f"{name}: concurrency group uses github.run_id"]
    side = call_side(group)
    missing = []
    if "github.workflow" not in side:
        missing.append("github.workflow")
    if "github.ref" not in side:
        missing.append("github.ref")
    if missing:
        return [f"{name}: call-side group is missing {', '.join(missing)}"]
    return []


def main(argv: list[str]) -> int:
    """Check every workflow under the given directory."""
    root = Path(argv[1] if len(argv) > 1 else ".github/workflows")
    found: list[str] = []
    for path in sorted(root.glob("*.yml")):
        found.extend(problems(path.read_text(encoding="utf-8"), path.name))
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print(f"concurrency groups ok ({root})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
