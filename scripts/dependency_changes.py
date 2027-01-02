"""Test helper: run dependency_licenses.py on stand-in changes of the dependency graph."""

from __future__ import annotations

import json
import subprocess
from typing import Any

import dependency_licenses as dl
import pytest

SOURCE = "https://github.com/o/dep"


def change(license_text: str | None, **values: Any) -> dict[str, Any]:
    """Return one added runtime change of the dependency graph."""
    base = {
        "change_type": "added", "manifest": "uv.lock", "name": "dep", "version": "1.0",
        "license": license_text, "source_repository_url": None, "scope": "runtime",
    }
    return {**base, **values}


class Gh:
    """Stand-in for ``gh``: one comparison, and the licence of each repository."""

    def __init__(self, changes: list[dict[str, Any]], repository_license: str = "", code: int = 0) -> None:
        self.changes, self.repository_license, self.code = changes, repository_license, code
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(command)
        # The license lookup asks for one field. Every other call is the comparison.
        if command[-1] == ".license.spdx_id":
            out = self.repository_license
            return subprocess.CompletedProcess(command, 0 if out else 1, stdout=out + "\n", stderr="")
        out = "".join(json.dumps(item) + "\n" for item in self.changes)
        return subprocess.CompletedProcess(command, self.code, stdout=out, stderr="gh: Not Found")


def check(
    monkeypatch: pytest.MonkeyPatch, deny: str, changes: list[dict[str, Any]], allow: str = "", **gh: Any
) -> tuple[int, Gh]:
    """Run the script for one comparison."""
    stub = Gh(changes, **gh)
    monkeypatch.setattr(dl.subprocess, "run", stub)
    monkeypatch.setenv("DENY_LICENSES", deny)
    monkeypatch.setenv("ALLOW_LICENSES", allow)
    return dl.main(["--repository", "o/r", "--base", "a" * 40, "--head", "b" * 40]), stub
