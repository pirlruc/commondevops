"""A breaking change passes only with a higher major version (APP-HTTP-004, CMN-BUG-13)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "openapi-diff.sh"


def diff(
    tmp_path: Path, base: str | None, revised: str | None, code: int = 1, **env: str
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Compare two documents with a stub oasdiff that finds a break or not."""
    for name, version in (("base.yaml", base), ("revised.yaml", revised)):
        info = "info: {title: t}" if version is None else f"info: {{title: t, version: '{version}'}}"
        (tmp_path / name).write_text(f"openapi: 3.0.3\n{info}\npaths: {{}}\n")
    stub = tmp_path / "oasdiff"
    stub.write_text(f"#!/bin/sh\necho 'removed path /pets'\nexit {code}\n")
    stub.chmod(0o755)
    summary = tmp_path / "summary"
    summary.write_text("")
    path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
    result = subprocess.run(
        ["bash", str(SCRIPT), "base.yaml", "revised.yaml"],
        cwd=tmp_path, capture_output=True, text=True, check=False,
        env={"PATH": path, "OASDIFF": str(stub), "GITHUB_STEP_SUMMARY": str(summary), **env},
    )
    return result, summary.read_text()


@pytest.mark.parametrize(("base", "revised"), [("1.2.0", "2.0.0"), ("1", "2"), ("v1.9", "v10.0"), ("1.0.0", "2.0.0-rc1")])
def test_a_higher_major_passes_and_lists_the_changes(tmp_path: Path, base: str, revised: str) -> None:
    """The summary holds the findings."""
    result, summary = diff(tmp_path, base, revised)
    assert result.returncode == 0, result.stderr
    assert "removed path /pets" in result.stdout
    assert "removed path /pets" in summary


@pytest.mark.parametrize(
    ("base", "revised"),
    [("1.2.0", "1.3.0"), ("2.0.0", "1.0.0"), (None, "2.0.0"), ("1.0.0", None), ("one", "2.0.0"), ("2026-01-01", "2027-01-01")],
)
def test_every_other_break_fails(tmp_path: Path, base: str | None, revised: str | None) -> None:
    """The same or a lower major, a missing version, and an unreadable one."""
    result, summary = diff(tmp_path, base, revised)
    assert result.returncode == 1
    assert "removed path /pets" in summary


def test_advisory_findings_pass(tmp_path: Path) -> None:
    """With blocking false the check is green and the summary holds the findings."""
    result, summary = diff(tmp_path, "1.0.0", "1.1.0", OPENAPI_DIFF_BLOCKING="false")
    assert result.returncode == 0
    assert "removed path /pets" in summary


def test_a_tool_error_is_not_a_finding(tmp_path: Path) -> None:
    """Neither a higher major nor blocking false hides it."""
    assert diff(tmp_path, "1.0.0", "2.0.0", code=102, OPENAPI_DIFF_BLOCKING="false")[0].returncode == 102


def test_no_break_writes_no_summary(tmp_path: Path) -> None:
    """A compatible change passes."""
    result, summary = diff(tmp_path, "1.0.0", "1.0.0", code=0)
    assert (result.returncode, summary) == (0, "")
