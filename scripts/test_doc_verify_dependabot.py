"""common-doc-verify checks the Dependabot file of the caller (CMN-AUDIT22-001-T13).

The checker is in the private scaffold, which CI cannot read, so a stub stands
for it. The tests cover what the step does around the script.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, step

STEP = "Dependabot policy"
SCRIPT = "check-dependabot-from.py"


def workflow() -> dict:
    """Return the parsed workflow. YAML reads a bare ``on`` key as True."""
    return yaml.safe_load((WORKFLOWS / "common-doc-verify.yml").read_text())


def job_step(name: str) -> dict:
    """Return the step whose name starts with ``name``."""
    return next(item for item in workflow()["jobs"]["verify"]["steps"] if item.get("name", "").startswith(name))


@pytest.mark.parametrize("trigger", ["workflow_call", "workflow_dispatch"])
def test_the_input_is_off_by_default(trigger: str) -> None:
    """A caller opts in until the next major release."""
    given = workflow()[True][trigger]["inputs"]["run_dependabot_policy"]
    assert (given["type"], given["default"]) == ("boolean", False)


def test_the_input_names_the_next_default() -> None:
    """The description says when the default changes."""
    given = workflow()[True]["workflow_call"]["inputs"]["run_dependabot_policy"]
    assert "next major release defaults to true" in given["description"]


def test_the_step_is_gated_and_reaches_the_gate() -> None:
    """The input turns the step on, and its outcome is part of the job result."""
    found = job_step(STEP)
    assert (found["if"], found["continue-on-error"]) == ("inputs.run_dependabot_policy", True)
    assert job_step("Gate")["env"]["DEPPOLICY"] == f"${{{{ steps.{found['id']}.outcome }}}}"
    assert '"dependabot=${DEPPOLICY}"' in job_step("Gate")["run"]


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A caller with a Dependabot file, and a venv whose pip does nothing."""
    for folder in (".github", ".ci-venv/bin", "_commondevops/scripts"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / ".github" / "dependabot.yml").write_text("version: 2\nupdates: []\n")
    (tmp_path / "_commondevops" / "scripts" / "requirements.txt").write_text("")
    for tool, body in (("python", 'exec sh "$@"'), ("pip", ":")):
        stub = tmp_path / ".ci-venv" / "bin" / tool
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
    return tmp_path


def checker(caller: Path, folder: str, status: int = 0) -> None:
    """Write a stub of the checker that prints its path and argument."""
    (caller / folder).mkdir(parents=True, exist_ok=True)
    (caller / folder / SCRIPT).write_text(f'echo "ran $0 $1"\nexit {status}\n')


def run(caller: Path, **env: str) -> tuple[int, str]:
    """Run the step with sh, as the job does."""
    base = {"PATH": "/usr/bin:/bin", "SCRIPTS_DIR": "", "SCAFFOLD_LEFT_OUT": "", "PYTHON_REQUIREMENTS": ""}
    done = subprocess.run(
        ["sh", "-e", "-c", step("common-doc-verify.yml", "verify", STEP)],
        cwd=caller,
        env={**base, **env},
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize(
    ("present", "chosen"),
    [
        (["tools", "scripts", ".github/scaffold/scripts"], "tools"),
        (["scripts", ".github/scaffold/scripts"], "scripts"),
        ([".github/scaffold/scripts"], ".github/scaffold/scripts"),
    ],
)
def test_the_search_order(caller: Path, present: list[str], chosen: str) -> None:
    """scripts_dir wins over scripts/, which wins over the scaffold. The root is the argument."""
    for folder in present:
        checker(caller, folder)
    assert run(caller, SCRIPTS_DIR="tools") == (0, f"ran {chosen}/{SCRIPT} .\n")


@pytest.mark.parametrize("status", [0, 1])
def test_the_result_of_the_checker_is_the_result_of_the_step(caller: Path, status: int) -> None:
    """A finding fails the step."""
    checker(caller, "scripts", status)
    assert run(caller)[0] == status


def test_without_the_script(caller: Path) -> None:
    """The step fails and names the secret; a run without the scaffold leaves it out."""
    status, log = run(caller)
    assert status == 1
    assert "CI-035" in log
    assert "scaffold_token" in log
    status, log = run(caller, SCAFFOLD_LEFT_OUT="true")
    assert status == 0
    assert "::notice::" in log
    assert "CI-024" in log


def test_a_caller_without_a_dependabot_file(caller: Path) -> None:
    """There is nothing to check, also without the script."""
    (caller / ".github" / "dependabot.yml").unlink()
    status, log = run(caller)
    assert status == 0
    assert "::notice::" in log
