"""Setup that many script tests share: files, a git repository, and the environment."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

IDENTITY = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false")


def write_files(root: Path, files: dict[str, str]) -> Path:
    """Write each file below ``root``, with its folders, and return ``root``."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def git(root: Path, *args: str) -> None:
    """Run git in ``root`` with a test identity."""
    subprocess.run(["git", *IDENTITY, *args], cwd=root, check=True, capture_output=True)


def set_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    """Set environment variables for one test."""
    for name, value in values.items():
        monkeypatch.setenv(name, value)
