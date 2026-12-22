"""Test helper: run a step of a workflow with stub tools such as gh and cosign."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def step(workflow: str, job: str, name: str) -> str:
    """Return the script of the step whose name starts with ``name``.

    Args:
        workflow: File name in ``.github/workflows``.
        job: Job id.
        name: Start of the step name.

    Returns:
        The shell script of the first match.
    """
    parsed = yaml.safe_load((WORKFLOWS / workflow).read_text())
    steps = parsed["jobs"][job]["steps"]
    return str(next(item["run"] for item in steps if item.get("name", "").startswith(name)))


def workspace(tmp_path: Path) -> Path:
    """A workspace with one release file and stubs that log their arguments."""
    (tmp_path / "bin").mkdir()
    for tool in ("gh", "cosign"):
        stub = tmp_path / "bin" / tool
        stub.write_text(
            f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n'
            'case " $FAIL " in *" $1-$2 "* | *" $1 "*) exit 1 ;; esac\n'
        )
        stub.chmod(0o755)
    (tmp_path / "release-out").mkdir()
    (tmp_path / "release-out" / "app.tgz").write_text("x")
    return tmp_path


def run(work: Path, script: str, **env: str) -> tuple[int, str]:
    """Run a step with bash and return its exit code and the tool log.

    Args:
        work: Directory from ``workspace``.
        script: Shell script of one step.
        env: Step environment. ``FAIL`` names the subcommands that exit 1.

    Returns:
        The exit code, and one log line per ``gh`` or ``cosign`` call.
    """
    log = work / "log"
    log.write_text("")
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "FAIL": ""}
    result = subprocess.run(
        ["bash", "-e", "-c", script], cwd=work, env={**base, **env}, capture_output=True, check=False
    )
    return result.returncode, log.read_text()


def stub(folder: Path, tool: str, body: str) -> None:
    """Write an executable shell stub for one tool.

    Args:
        folder: Directory that ``shell`` puts first on PATH.
        tool: Name of the tool.
        body: Shell lines the stub runs.
    """
    path = folder / tool
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def shell(script: str, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    """Run a step with bash, with ``cwd`` first on PATH, and capture its output.

    Args:
        script: Shell script of one step.
        cwd: Working directory, which also holds the stubs.
        env: Step environment.

    Returns:
        The finished process with its text output.
    """
    base = {"PATH": f"{cwd}:{os.environ['PATH']}"}
    return subprocess.run(["bash", "-c", script], cwd=cwd, env={**base, **env}, capture_output=True, text=True, check=False)
