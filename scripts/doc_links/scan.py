# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Collect documentation files, skipping nested checkouts."""

from __future__ import annotations

from pathlib import Path

# Installed or generated trees. A name that can hold authored files, such as
# build, is not listed.
SKIP_DIR_NAMES = {
    ".androiddevops",
    ".devops",
    ".git",
    ".nodedevops",
    ".pytest_cache",
    ".rustdevops",
    ".stryker-tmp",
    ".terraform",
    ".venv",
    "__pycache__",
    "_commondevops",
    "coverage",
    "dist",
    "node_modules",
    "playwright-report",
    "test-results",
    "vendor",
    "venv",
}
DOC_GLOBS = ("*.md", "*.mdc")


def is_excluded(rel: Path, excludes: tuple[str, ...]) -> bool:
    """Return True when ``rel`` lies in a skipped folder, or is or lies under an excluded path."""
    if any(part in SKIP_DIR_NAMES for part in rel.parts):
        return True
    return any(rel == Path(item) or Path(item) in rel.parents for item in excludes)


def is_skipped(path: Path, root: Path, excludes: tuple[str, ...] = ()) -> bool:
    """Return True under a skipped or excluded path, a nested git tree, or a virtual environment."""
    try:
        rel = path.relative_to(root)
    except ValueError:
        return True
    if is_excluded(rel, excludes):
        return True
    current = path.parent
    while current != root and current != current.parent:
        if (current / ".git").exists() or (current / "pyvenv.cfg").is_file():
            return True
        current = current.parent
    return False


def collect_doc_files(root: Path, excludes: tuple[str, ...] = ()) -> list[Path]:
    """Return sorted markdown and Cursor-rule files under ``root``, less ``excludes``."""
    files: list[Path] = []
    for glob in DOC_GLOBS:
        files.extend(p for p in root.rglob(glob) if not is_skipped(p, root, excludes))
    return sorted(files)
