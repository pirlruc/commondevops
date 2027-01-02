"""Each token of a caller has an input and its own name in the report (CI-038)."""

from __future__ import annotations

import datetime as dt
import os
import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS

SCRIPT = Path(__file__).resolve().parent / "check-token-expiry.sh"
NEW = ("packages_token", "release_token")


def audit(tmp_path: Path, days: int, **tokens: str) -> subprocess.CompletedProcess[str]:
    """Run the audit with a curl stub that names an expiry."""
    expiry = dt.datetime.now(dt.UTC) + dt.timedelta(days=days, hours=1)
    stub = tmp_path / "curl"
    stub.write_text(f'#!/bin/sh\necho "github-authentication-token-expiration: {expiry:%Y-%m-%d %H:%M:%S} UTC"\n')
    stub.chmod(0o755)
    env = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", **tokens}
    return subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("name", NEW)
def test_the_token_is_reported_by_its_name(tmp_path: Path, name: str) -> None:
    """With its remaining days, and over 90 days it fails."""
    end = f"{dt.datetime.now(dt.UTC) + dt.timedelta(days=30, hours=1):%Y-%m-%d}"
    assert f"{name} expires in 30 days, on {end}" in audit(tmp_path, 30, **{name.upper(): "t"}).stdout
    result = audit(tmp_path, 120, **{name.upper(): "t"})
    assert result.returncode == 1
    assert f"{name} expires in 120 days" in result.stderr


def test_a_call_without_them_passes(tmp_path: Path) -> None:
    """A caller sees no change."""
    result = audit(tmp_path, 30, CHECKOUT_TOKEN="t")
    assert result.returncode == 0
    assert "packages_token" not in result.stdout + result.stderr


@pytest.mark.parametrize("name", NEW)
def test_the_workflow_passes_the_secret_on(name: str) -> None:
    """The secret is optional."""
    workflow = yaml.safe_load((WORKFLOWS / "common-token-audit.yml").read_text())
    assert workflow[True]["workflow_call"]["secrets"][name]["required"] is False
    env = workflow["jobs"]["audit"]["steps"][-1]["env"]
    assert env[name.upper()] == "${{ secrets." + name + " }}"
