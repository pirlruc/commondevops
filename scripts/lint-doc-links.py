#!/usr/bin/env python3
# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Validate relative markdown and Cursor-rule links under the repository root.

The modules live in scripts/doc_links/, so each meets PY-CPLX-002. Consumers
receive templates/lint-doc-links.py, which scripts/build_lint_doc_links.py builds
from this file and that package. Change them here and run the build.

Root resolution (first match wins): ``--root``, ``CONSUMING_REPO_ROOT``,
``git rev-parse --show-toplevel`` from the current working directory. A ``.git``
file whose contents start with ``gitdir:`` is a submodule boundary and is not
treated as the repo root, so a vendored copy of this script does not silently
lint the wrong tree.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Arguments:
    """The parsed command line, typed once so no ``Any`` leaves the parser."""

    root: Path | None
    exclude: tuple[str, ...]


def parse_args(argv: list[str] | None) -> Arguments:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        help="Repository root to scan (overrides env and git detection)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATH",
        help="Folder or file under the root to skip; repeat for more",
    )
    namespace = parser.parse_args(argv)
    root = None if namespace.root is None else Path(namespace.root)
    return Arguments(root=root, exclude=tuple(str(item) for item in namespace.exclude))


def main(argv: list[str] | None = None) -> int:
    """Lint relative links; return 0 on success, 1 on failures."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from doc_links.check import check_file
    from doc_links.root import resolve_root
    from doc_links.scan import collect_doc_files

    args = parse_args(argv)
    root = resolve_root(args.root)
    doc_files = collect_doc_files(root, args.exclude)
    if not doc_files:
        print(f"ERROR: no markdown or Cursor-rule files found under {root}", file=sys.stderr)
        return 1
    failures: list[str] = []
    for md_file in doc_files:
        failures.extend(check_file(md_file, root))
    if not failures:
        print("Markdown link check passed.")
        return 0
    print("ERROR: Broken markdown links found:")
    for item in failures:
        print(f"  - {item}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
