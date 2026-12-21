"""Repository root discovery and documentation file collection for link linting.

Resolves the target repository root while skipping nested git submodules and
vendored trees.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

# Installed or generated trees. A name that can hold authored files, such as
# build, is not listed.
SKIP_DIR_NAMES = {
    ".git",
    ".pytest_cache",
    ".terraform",
    ".venv",
    "__pycache__",
    "_commondevops",
    "node_modules",
    "vendor",
    "venv",
}
DOC_GLOBS = ("*.md", "*.mdc")


def git_toplevel(cwd: Path) -> Path | None:
    """Return ``git rev-parse --show-toplevel`` for ``cwd``, or None.

    Args:
        cwd: Directory from which to query git.

    Returns:
        Resolved repository root path, or None if git fails or is absent.
    """
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    text = completed.stdout.strip()
    return Path(text).resolve() if text else None


def is_submodule_git(git_path: Path) -> bool:
    """Return True when ``.git`` is a gitdir pointer file (submodule/worktree).

    Args:
        git_path: Path to a ``.git`` entry.

    Returns:
        True when ``git_path`` is a readable file starting with ``gitdir:``.
    """
    if not git_path.is_file():
        return False
    try:
        return git_path.read_text(encoding="utf-8").lstrip().startswith("gitdir:")
    except OSError:
        return False


def walk_repo_root(start: Path) -> Path | None:
    """Walk up from ``start``, skipping submodule checkouts.

    Args:
        start: Starting directory path.

    Returns:
        First ancestor containing ``README.md`` and a non-submodule ``.git``, or None.
    """
    current = start.resolve()
    for candidate in (current, *current.parents):
        git_path = candidate / ".git"
        if not (candidate / "README.md").is_file() or not git_path.exists():
            continue
        if not is_submodule_git(git_path):
            return candidate
    return None


def resolve_root(cli_root: Path | None) -> Path:
    """Resolve the invoking repository root.

    Args:
        cli_root: Optional ``--root`` override passed on the CLI.

    Returns:
        Resolved directory path to scan.
    """
    if cli_root is not None:
        return cli_root.expanduser().resolve()
    env = os.environ.get("CONSUMING_REPO_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    cwd = Path.cwd()
    return git_toplevel(cwd) or walk_repo_root(cwd) or cwd.resolve()


def _in_foreign_tree(path: Path, root: Path) -> bool:
    """Return True when a repository or virtual environment sits above ``path``.

    Args:
        path: Candidate documentation file path.
        root: Repository root boundary.

    Returns:
        True when a directory between ``root`` and ``path`` holds ``.git`` or
        ``pyvenv.cfg``. The second marks a virtual environment under any name.
    """
    current = path.parent
    while current != root and current != current.parent:
        if (current / ".git").exists() or (current / "pyvenv.cfg").is_file():
            return True
        current = current.parent
    return False


def is_skipped(path: Path, root: Path) -> bool:
    """Return True when ``path`` sits under a skipped or nested-git directory.

    Args:
        path: Candidate documentation file path.
        root: Repository root directory.

    Returns:
        True when ``path`` should be ignored during scanning.
    """
    try:
        rel = path.relative_to(root)
    except ValueError:
        return True
    if SKIP_DIR_NAMES.intersection(rel.parts):
        return True
    return _in_foreign_tree(path, root)


def collect_doc_files(root: Path) -> list[Path]:
    """Return sorted markdown and Cursor-rule files under ``root``.

    Args:
        root: Repository root directory to walk.

    Returns:
        Sorted list of non-skipped ``*.md`` and ``*.mdc`` paths.
    """
    files: list[Path] = []
    for glob in DOC_GLOBS:
        files.extend(p for p in root.rglob(glob) if not is_skipped(p, root))
    return sorted(files)
