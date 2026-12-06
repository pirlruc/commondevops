#!/usr/bin/env python3
"""Advisory: changed paths the linked task text does not name.

Reads task ids from a pull request title and body, extracts the matching
manifest slices from ``docs/issues.yml``, and reports changed paths not named
there or on the allowlist. Never fails.
"""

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
    """Return task ids cited in a pull request title or body.

    Args:
        text: Pull request title and/or body text.

    Returns:
        Ordered list of task ids matching ``[PREFIX-T<n>]``.
    """
    return _TASK.findall(text)


def scope_text(manifest: str, ids: list[str]) -> str:
    """Return manifest slices for the cited tasks and their epic ids.

    Args:
        manifest: Full text of ``docs/issues.yml``.
        ids: Task ids referenced by the pull request.

    Returns:
        Concatenated manifest lines belonging to the cited tasks and epics.
    """
    if not ids:
        return ""
    wanted = set(ids)
    for task_id in ids:
        epic = task_id.rsplit("-T", 1)[0]
        wanted.add(epic)
    chunks: list[str] = []
    keep = False
    for line in manifest.splitlines():
        if re.match(r"\s*- id:\s+\S+", line):
            keep = any(item in line for item in wanted)
        if keep:
            chunks.append(line)
    return "\n".join(chunks)


def mentioned(scope: str) -> set[str]:
    """Return path-like tokens found in the scope text.

    Args:
        scope: Extracted manifest slice text.

    Returns:
        Set of backtick-stripped path tokens.
    """
    return {token.strip("`") for token in _PATH.findall(scope)}


def outside_scope(changed: list[str], scope: str) -> list[str]:
    """Return changed paths not named in ``scope`` and not allowlisted.

    Args:
        changed: Repo-relative paths modified by the pull request.
        scope: Extracted manifest slice text.

    Returns:
        Changed paths that do not match any scope token or allowlist entry.
    """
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
    """Return paths changed between ``base`` and HEAD.

    Args:
        root: Repository root directory.
        base: Git base ref or commit SHA.

    Returns:
        List of changed repo-relative paths, or empty list on git error.
    """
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


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for the scope audit check.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Parsed argparse namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--title", default="")
    parser.add_argument("--body", default="")
    parser.add_argument("--base", default="")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args(argv)


def _format_report(ids: list[str], missing: list[str]) -> str:
    """Render the markdown scope audit summary.

    Args:
        ids: Cited task ids.
        missing: Changed paths outside the declared scope.

    Returns:
        Formatted markdown summary ending with a newline.
    """
    lines = ["# Scope audit", ""]
    if ids:
        lines.append("Tasks: " + ", ".join(ids))
    else:
        lines.append("No task id in the pull request title or body.")
    if missing:
        lines.append("")
        lines.append("Paths not named by the linked task or epic:")
        lines.extend(f"- `{path}`" for path in missing)
    elif ids:
        lines.append("Every changed path is named or allowlisted.")
    return "\n".join(lines) + "\n"


def _write_summary(text: str) -> None:
    """Append ``text`` to ``GITHUB_STEP_SUMMARY`` when configured.

    Args:
        text: Markdown report to append.
    """
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(text)


def main(argv: list[str] | None = None) -> int:
    """Print the advisory and exit 0 even when paths sit outside the scope.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit status (0, or 1 only on ``--self-test`` failure).
    """
    args = _parse_args(argv)
    if args.self_test:
        return _self_test()
    root = args.root.resolve()
    manifest_path = root / "docs" / "issues.yml"
    manifest = (
        manifest_path.read_text(encoding="utf-8") if manifest_path.is_file() else ""
    )
    ids = task_ids(f"{args.title}\n{args.body}")
    scope = scope_text(manifest, ids)
    changed = changed_paths(root, args.base) if args.base else []
    text = _format_report(ids, outside_scope(changed, scope))
    _write_summary(text)
    sys.stdout.write(text)
    return 0


def _self_test() -> int:
    """Verify named paths stay in scope while unnamed paths are reported.

    Returns:
        0 when self-test assertions pass, 1 otherwise.
    """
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
