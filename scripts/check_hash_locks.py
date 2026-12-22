#!/usr/bin/env python3
"""Resolve each hash-locked requirements file before a job installs it (CI-039).

A lock that hashes only the top-level tool passes review and every job that does
not install it. The first install with ``--require-hashes`` then stops on the
first transitive package without a pin, which can be a scheduled job weeks later.
This check reads each listed file and resolves it in a dry run, so a missing pin
or hash fails on the pull request that changes the lock (CMN-LOCKCHK-001).

Usage:
    check_hash_locks.py ROOT PATTERN [PATTERN ...] --python-version 3.13 [--uv PATH]

uv resolves each file for an empty environment of the target version, because uv
reads environment markers for that version and pip reads them for itself.

A pattern is a path or a glob below ROOT. A pattern that matches no file fails,
because the check would otherwise pass without reading anything (CI-022, CI-035).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class Settings:
    """How to resolve the locks.

    Attributes:
        uv: Path of the uv binary.
        python_version: Target interpreter version, such as 3.13.
        scratch: Folder for the empty environment.
    """

    uv: str
    python_version: str
    scratch: Path


def expand(root: Path, patterns: Sequence[str]) -> tuple[list[Path], list[str]]:
    """Return the files that the patterns name, and one error per empty pattern.

    Args:
        root: Directory the patterns are relative to.
        patterns: Paths or globs.
    """
    files: list[Path] = []
    errors: list[str] = []
    for pattern in patterns:
        found = sorted(p for p in root.glob(pattern) if p.is_file())
        if not found:
            errors.append(f"{pattern}: no file matches, so nothing was checked")
        files.extend(f for f in found if f not in files)
    return files, errors


def requirement_lines(text: str) -> list[str]:
    """Return the logical requirement lines, joined over line continuations.

    Args:
        text: Content of a requirements file.
    """
    joined = text.replace("\\\n", " ")
    lines = (line.split(" #", 1)[0].strip() for line in joined.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def static_errors(name: str, text: str) -> list[str]:
    """Return what makes a lock unusable with ``--require-hashes``, read as text.

    Args:
        name: File name for the messages.
        text: Content of the file.
    """
    errors: list[str] = []
    lines = requirement_lines(text)
    for line in lines:
        if line.startswith(("-r", "-c", "--requirement", "--constraint")):
            errors.append(f"{name}: '{line.split()[0]}' includes another file; list that file instead")
        elif line.startswith("-"):
            continue
        elif "==" not in line.split("--hash", 1)[0]:
            errors.append(f"{name}: {line.split()[0]} is not pinned with ==")
        elif "--hash=" not in line:
            errors.append(f"{name}: {line.split()[0]} has no --hash")
    if not any(not line.startswith("-") for line in lines):
        errors.append(f"{name}: no requirement, so nothing was checked")
    return errors


def venv_command(uv: str, python_version: str, venv: Path) -> list[str]:
    """Return the uv command that makes an empty environment of the target version.

    Args:
        uv: Path of the uv binary.
        python_version: Target interpreter version, such as 3.13.
        venv: Folder of the environment.
    """
    return [uv, "venv", "--quiet", "--no-config", "--python", python_version, str(venv)]


def resolve_command(uv: str, path: Path, venv: Path) -> list[str]:
    """Return the uv command that resolves one lock without installing it.

    uv reads environment markers for the target interpreter, which pip does not.

    Args:
        uv: Path of the uv binary.
        path: The lock file.
        venv: The environment of the target version.
    """
    return [uv, "pip", "install", "--dry-run", "--require-hashes", "--no-config", "-r", str(path), "--python", str(venv)]


def resolve_error(uv: str, path: Path, venv: Path, run: Runner) -> str:
    """Return the tail of uv's error when the lock does not resolve, or an empty text.

    Args:
        uv: Path of the uv binary.
        path: The lock file.
        venv: The environment of the target version.
        run: Runs a command and returns its result.
    """
    result = run(resolve_command(uv, path, venv))
    if result.returncode == 0:
        return ""
    tail = [line for line in (result.stderr or result.stdout).splitlines() if line.strip()][-6:]
    return f"{path}: it does not install with --require-hashes:\n  " + "\n  ".join(tail)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command and capture its text output."""
    return subprocess.run(command, capture_output=True, text=True, check=False)


def read_locks(root: Path, files: Sequence[Path], errors: list[str]) -> list[Path]:
    """Return the locks that pass the static checks, and add the errors of the others.

    Args:
        root: Directory the paths are shown relative to.
        files: The lock files.
        errors: Receives one entry per problem.
    """
    readable: list[Path] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"{path}: cannot read it: {exc}")
            continue
        found = static_errors(str(path.relative_to(root)), text)
        errors.extend(found)
        readable.extend([] if found else [path])
    return readable


def check(root: Path, patterns: Sequence[str], settings: Settings, run: Runner = _run) -> list[str]:
    """Return every error for the listed locks.

    Args:
        root: Directory the patterns are relative to.
        patterns: Paths or globs of hash-locked files.
        settings: The uv binary, the target version and a scratch folder.
        run: Runs a command and returns its result.
    """
    files, errors = expand(root, patterns)
    readable = read_locks(root, files, errors)
    if not readable:
        return errors
    venv = settings.scratch / "lock-venv"
    made = run(venv_command(settings.uv, settings.python_version, venv))
    if made.returncode != 0:
        return [*errors, f"no Python {settings.python_version} environment: {(made.stderr or made.stdout).strip()}"]
    for path in readable:
        message = resolve_error(settings.uv, path, venv, run)
        errors.extend([message] if message else [])
    return errors


def main(argv: Sequence[str] | None = None, run: Runner = _run) -> int:
    """Check the locks and print one line per problem.

    Args:
        argv: Command-line arguments without the program name.
        run: Runs a command and returns its result.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("patterns", nargs="+")
    parser.add_argument("--python-version", required=True)
    parser.add_argument("--uv", default="uv")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as scratch:
        errors = check(args.root, args.patterns, Settings(args.uv, args.python_version, Path(scratch)), run)
    for error in errors:
        print(f"::error::{error}")
    if errors:
        return 1
    print(f"hash locks ok ({len(args.patterns)} patterns, Python {args.python_version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
