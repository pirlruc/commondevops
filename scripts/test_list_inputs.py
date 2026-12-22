"""List inputs are read whole, not up to the first line break (CMN-LISTALL-001)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"


def step(workflow: str, job: str, name: str) -> str:
    """Return the run script of one named step."""
    parsed = yaml.safe_load((WORKFLOWS / f"{workflow}.yml").read_text(encoding="utf-8"))
    return str(next(s["run"] for s in parsed["jobs"][job]["steps"] if s.get("name") == name))


def run(script: str, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run a step script with bash and a small environment."""
    return subprocess.run(
        ["bash", "-c", script],
        cwd=cwd,
        env={"PATH": f"{cwd}:{os.environ['PATH']}", **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_every_image_line_is_validated(tmp_path: Path) -> None:
    """An invalid ref on the second line stops the job before any registry call."""
    script = step("common-release-digests", "digests", "Append digest table")
    env = {"EVENT": "push", "ACTION": "", "TAG": "v1.0.0", "OWNER": "o", "DEPRECATED_SCRIPTS_REF": ""}
    result = run(script, tmp_path, {**env, "IMAGES": "ghcr.io/o/a:v1.0.0\nnot-an-image"})
    assert result.returncode == 1
    assert "not-an-image is not a ghcr.io/o image tag" in result.stdout


def test_yamllint_gets_every_path(tmp_path: Path) -> None:
    """Each line of yamllint_paths reaches yamllint."""
    stub = tmp_path / "yamllint"
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > args.txt\n')
    stub.chmod(0o755)
    script = step("common-infra-lint", "lint", "yamllint")
    result = run(script, tmp_path, {"YAMLLINT_PATHS": "a.yml b.yml\nc.yml\n\nd.yml"})
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "args.txt").read_text().split() == ["a.yml", "b.yml", "c.yml", "d.yml"]
