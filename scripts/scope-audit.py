#!/usr/bin/env python3
"""Advisory: changed paths the linked task text does not name. Never fails."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

_TASK = re.compile(r"\[([A-Z][A-Z0-9-]*-T\d+)\]")
_PATH = re.compile(r"[A-Za-z0-9_./-]+\.[A-Za-z0-9]+|[A-Za-z0-9_./-]+/")
_ALLOW = {
    "CHANGELOG.md",
    "docs/ai-agent-handoff.md",
    "docs/issues.yml",
    "docs/guardrail-deviations.yml",
}


def task_ids(text: str) -> list[str]:
    """Task ids cited in a pull request title or body."""
    return _TASK.findall(text)


def scope_text(manifest: str, ids: list[str]) -> str:
    """Manifest slices for the cited tasks and their epic ids."""
    if not ids:
        return ""
    wanted = set(ids)
    for task_id in ids:
        epic = task_id.rsplit("-T", 1)[0]
        wanted.add(epic)
    lines = manifest.splitlines()
    chunks: list[str] = []
    keep = False
    for line in lines:
        if re.match(r"\s*- id:\s+\S+", line):
            keep = any(item in line for item in wanted)
        if keep:
            chunks.append(line)
    return "\n".join(chunks)


def mentioned(scope: str) -> set[str]:
    """Path-like tokens in the scope text."""
    return {token.strip("`") for token in _PATH.findall(scope)}


def outside_scope(changed: list[str], scope: str) -> list[str]:
    """Changed paths that the scope text does not name and the allowlist skips."""
    tokens = mentioned(scope)
    missing: list[str] = []
    for path in changed:
        if path in _ALLOW:
            continue
        if any(
            path == token or path.endswith(token) or token.endswith(path)
            for token in tokens
        ):
            continue
        missing.append(path)
    return missing


def changed_paths(root: Path, base: str) -> list[str]:
    """Paths changed between base and HEAD."""
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line]


def main(argv: list[str] | None = None) -> int:
    """Print the advisory. Exit 0 even when paths sit outside the scope."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--title", default="")
    parser.add_argument("--body", default="")
    parser.add_argument("--base", default="")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return _self_test()
    root = args.root.resolve()
    manifest_path = root / "docs" / "issues.yml"
    manifest = (
        manifest_path.read_text(encoding="utf-8") if manifest_path.is_file() else ""
    )
    ids = task_ids(f"{args.title}\n{args.body}")
    scope = scope_text(manifest, ids)
    base = args.base or "HEAD"
    changed = changed_paths(root, base) if args.base else []
    missing = outside_scope(changed, scope)
    lines = ["# Scope audit", ""]
    if not ids:
        lines.append("No task id in the pull request title or body.")
    else:
        lines.append("Tasks: " + ", ".join(ids))
    if missing:
        lines.append("")
        lines.append("Paths not named by the linked task or epic:")
        lines.extend(f"- `{path}`" for path in missing)
    elif ids:
        lines.append("Every changed path is named or allowlisted.")
    text = "\n".join(lines) + "\n"
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)
    return 0


def _self_test() -> int:
    """A named path is in scope. An unnamed path is reported. The exit is 0."""
    manifest = "      - id: CMN-1-T1\n        files:\n          - scripts/a.sh\n"
    scope = scope_text(manifest, ["CMN-1-T1"])
    missing = outside_scope(["scripts/a.sh", "scripts/b.sh", "CHANGELOG.md"], scope)
    if missing != ["scripts/b.sh"]:
        print(f"error: self-test missing={missing}", file=sys.stderr)
        return 1
    if task_ids("feat: [CMN-1-T1] do the thing") != ["CMN-1-T1"]:
        print("error: self-test did not read the task id", file=sys.stderr)
        return 1
    print("scope audit self-test ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
