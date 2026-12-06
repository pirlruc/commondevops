#!/usr/bin/env python3
"""Validate relative markdown and Cursor-rule links under the repository root.

Copied from pirlruc/methodologies@1.2.1 common/scripts/lint-doc-links.py.
Refresh when bumping the methodologies pin. Vendored because both repos are
private and GITHUB_TOKEN cannot check out a sibling repository in CI.

Root resolution (first match wins): ``--root``, ``CONSUMING_REPO_ROOT``,
``git rev-parse --show-toplevel`` from the current working directory. A ``.git``
file whose contents start with ``gitdir:`` is a submodule boundary and is not
treated as the repo root, so a vendored copy of this script does not silently
lint the wrong tree.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from doc_links_fences import (
    ABS_PREFIXES,
    FENCE_OPEN,
    path_from_destination,
    strip_fences,
    strip_title,
)
from doc_links_parse import (
    REF_DEF,
    iter_destinations,
    read_inline_destination,
)
from doc_links_root import (
    DOC_GLOBS,
    SKIP_DIR_NAMES,
    collect_doc_files,
    git_toplevel,
    is_skipped,
    is_submodule_git,
    resolve_root,
    walk_repo_root,
)

__all__ = [
    "ABS_PREFIXES",
    "DOC_GLOBS",
    "FENCE_OPEN",
    "REF_DEF",
    "SKIP_DIR_NAMES",
    "candidate_targets",
    "check_file",
    "collect_doc_files",
    "git_toplevel",
    "is_repo_relative",
    "is_skipped",
    "is_submodule_git",
    "iter_destinations",
    "main",
    "parse_args",
    "path_from_destination",
    "read_inline_destination",
    "resolve_root",
    "strip_fences",
    "strip_title",
    "target_ok",
    "walk_repo_root",
]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        help="Repository root to scan (overrides env and git detection)",
    )
    return parser.parse_args(argv)


def is_repo_relative(path_only: str) -> bool:
    """Return True when ``path_only`` is not explicitly file-relative."""
    return not path_only.startswith(("./", "../")) and path_only not in {".", ".."}


def candidate_targets(source: Path, path_only: str, root: Path) -> list[Path]:
    """Return paths to try for a relative link (file-relative, then repo-root)."""
    targets = [source.parent / path_only]
    if is_repo_relative(path_only):
        targets.append(root / path_only)
    return targets


def target_ok(path: Path) -> bool:
    """Return True when ``path`` is a file, or a directory that contains README.md."""
    resolved = path.resolve()
    if resolved.is_file():
        return True
    return resolved.is_dir() and (resolved / "README.md").is_file()


def _format_failure(rel: Path, raw: str, md_file: Path, path_only: str, root: Path) -> str:
    """Format a broken-link error message for one unresolved destination."""
    target = (root / path_only if is_repo_relative(path_only) else md_file.parent / path_only).resolve()
    if target.is_dir():
        return f"{rel} -> {raw} (directory target; link a file)"
    return f"{rel} -> {raw}"


def check_file(md_file: Path, root: Path) -> list[str]:
    """Return failure strings for one documentation file."""
    failures: list[str] = []
    text = strip_fences(md_file.read_text(encoding="utf-8"))
    rel = md_file.relative_to(root)
    for raw in iter_destinations(text):
        path_only = path_from_destination(raw)
        if path_only is None:
            continue
        if any(target_ok(candidate) for candidate in candidate_targets(md_file, path_only, root)):
            continue
        failures.append(_format_failure(rel, raw, md_file, path_only, root))
    return failures


def main(argv: list[str] | None = None) -> int:
    """Lint relative links; return 0 on success, 1 on failures."""
    args = parse_args(argv)
    root = resolve_root(args.root)
    doc_files = collect_doc_files(root)
    if not doc_files:
        print(f"ERROR: no markdown or Cursor-rule files found under {root}", file=sys.stderr)
        return 1
    failures: list[str] = []
    for md_file in doc_files:
        failures.extend(check_file(md_file, root))
    if failures:
        print("ERROR: Broken markdown links found:")
        for item in failures:
            print(f"  - {item}")
        return 1
    print("Markdown link check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
