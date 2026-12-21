"""Create the checkouts that a job of a workflow expects, for a local run.

Everything is copied. A job can delete or rewrite its files, and the working
tree of the developer stays as it is.
"""

from __future__ import annotations

import shutil
import subprocess
from fnmatch import fnmatch
from pathlib import Path

IDENTITY = ("-c", "user.name=local", "-c", "user.email=local@localhost", "-c", "commit.gpgsign=false")


def git(root: Path, *args: str) -> str:
    """Return the output of one git command."""
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def files_of(root: Path) -> list[str]:
    """Return the tracked and the new files that exist, without ignored files."""
    names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    return sorted({name for name in names if name and (root / name).is_file()})


def _matches(name: str, patterns: list[str]) -> bool:
    """Return whether a pattern names the file or a folder above it."""
    return not patterns or any(
        fnmatch(name, pattern) or name.startswith(f"{pattern.strip('/')}/") for pattern in patterns
    )


def copy_files(source: Path, target: Path, patterns: list[str]) -> None:
    """Replace ``target`` with the files of ``source`` that match a pattern.

    Args:
        source: Working tree to read.
        target: Directory to create.
        patterns: Sparse-checkout patterns. Empty copies every file.
    """
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name in files_of(source):
        if not _matches(name, patterns):
            continue
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, destination)


def clone_with_changes(root: Path, target: Path) -> None:
    """Clone the caller and commit its uncommitted files in the clone.

    A history scan and a diff then read the same content as after the push. The
    submodule folders stay empty, as after ``actions/checkout``.

    Args:
        root: Working tree of the caller.
        target: Directory for the clone.
    """
    target.mkdir(parents=True, exist_ok=True)
    git(target, "init", "-q")
    git(target, "remote", "add", "origin", str(root))
    git(target, "fetch", "-q", "origin", "HEAD", "+refs/remotes/origin/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*")
    git(target, "checkout", "-q", "--detach", git(root, "rev-parse", "HEAD"))
    present = set(files_of(root))
    for name in set(files_of(target)) - present:
        (target / name).unlink()
    for name in present:
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, destination)
    for line in git(root, "ls-files", "-s").splitlines():
        mode, sha, _, path = line.split(maxsplit=3)
        if mode == "160000":
            (target / path).mkdir(parents=True, exist_ok=True)
            git(target, "update-index", "--add", "--cacheinfo", f"160000,{sha},{path}")
    git(target, "add", "-A")
    # An empty commit would move HEAD~1, which some gates compare with.
    if git(target, "status", "--porcelain"):
        git(target, *IDENTITY, "commit", "-q", "-m", "chore: local changes")


def submodule_at(root: Path, path: str, sha: str) -> Path:
    """Return a submodule of the caller when it is checked out at ``sha``.

    Args:
        root: Working tree of the caller.
        path: Path of the submodule.
        sha: Commit that the workflow asks for.

    Returns:
        The folder of the submodule.

    Raises:
        FileNotFoundError: The submodule is at another commit, or is not initialized.
    """
    folder = root / path
    if not (folder / ".git").exists() or git(folder, "rev-parse", "HEAD") != sha:
        raise FileNotFoundError(f"{path} is not checked out at {sha}. Run: git submodule update --init {path}")
    return folder
