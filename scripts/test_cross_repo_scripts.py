"""Reusable workflows run their helpers from a caller that has no scripts/ folder."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
# The caller vendors its own suppression checker by contract, so that a pull
# request is judged by the reviewed copy. Token audit checks out this repository
# at the workspace root.
CALLER_OWNED = {"common-suppression-diff.yml", "common-token-audit.yml"}
_CALLER_SCRIPT = re.compile(r"(?:^|\s)(?:bash|sh|python3?|source|\.) +(?:\./)?scripts/")


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A caller workspace with the tool checkout beside its own files."""
    scripts = tmp_path / "_commondevops" / "scripts"
    scripts.mkdir(parents=True)
    for name in ("openapi-diff.sh", "run-tlc.sh", "fetch-verified.sh", "scope-audit.py"):
        shutil.copy(ROOT / "scripts" / name, scripts / name)
    return tmp_path


def stub(directory: Path, name: str) -> Path:
    """Write an executable that prints its arguments."""
    path = directory / name
    path.write_text('#!/bin/sh\necho "$@"\n')
    path.chmod(0o755)
    return path


def run(caller: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    """Run a helper from the caller root."""
    return subprocess.run(
        ["bash", *args],
        cwd=caller,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_no_reusable_runs_a_caller_script() -> None:
    """A common-*.yml run step names scripts/ only when the caller owns the file."""
    offenders = [
        f"{path.name}:{number}"
        for path in sorted(WORKFLOWS.glob("common-*.yml"))
        if path.name not in CALLER_OWNED
        for number, line in enumerate(path.read_text().splitlines(), 1)
        if _CALLER_SCRIPT.search(line)
    ]
    assert offenders == []


def test_openapi_diff_uses_caller_paths(caller: Path) -> None:
    """Relative documents resolve in the caller."""
    (caller / "base.yaml").write_text("a")
    (caller / "api.yaml").write_text("b")
    tool = "_commondevops/scripts/openapi-diff.sh"
    result = run(caller, tool, "base.yaml", "api.yaml", OASDIFF=str(stub(caller, "oasdiff")))
    assert result.returncode == 0
    assert result.stdout.strip() == "breaking --fail-on ERR base.yaml api.yaml"


def test_openapi_diff_fails_on_a_missing_document(caller: Path) -> None:
    """A wrong path is an error and not a pass."""
    result = run(caller, "_commondevops/scripts/openapi-diff.sh", "base.yaml", "typo.yaml")
    assert result.returncode == 1
    assert "typo.yaml does not exist" in result.stderr


def tlc(caller: Path, specs: str, **env: str) -> subprocess.CompletedProcess[str]:
    """Run TLC with a docker stub and a jar that is already present."""
    stub(caller, "docker")
    jar = caller / "tla2tools.jar"
    jar.write_text("jar")
    path = f"{caller}{os.pathsep}{os.environ['PATH']}"
    return run(
        caller, "_commondevops/scripts/run-tlc.sh", specs, PATH=path, TLA_JAR="tla2tools.jar", **env
    )


def test_tlc_mounts_the_caller_model(caller: Path) -> None:
    """The model directory and the jar are mounted by absolute path."""
    (caller / "specs").mkdir()
    (caller / "specs" / "A.tla").write_text("m")
    (caller / "specs" / "A.cfg").write_text("c")
    result = tlc(caller, "specs")
    assert result.returncode == 0
    assert f"-v {caller}/specs:/work" in result.stdout
    assert f"-v {caller}/tla2tools.jar:/opt/tla2tools.jar:ro" in result.stdout


@pytest.mark.parametrize("specs", ["typo", "empty"])
def test_tlc_fails_without_a_model(caller: Path, specs: str) -> None:
    """A missing or empty directory fails unless the caller opts out."""
    (caller / "empty").mkdir()
    assert tlc(caller, specs).returncode == 1
    assert tlc(caller, specs, TLA_ALLOW_MISSING="true").returncode == 0
