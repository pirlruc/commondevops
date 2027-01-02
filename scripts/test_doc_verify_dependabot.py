"""common-doc-verify checks the Dependabot file of the caller (CMN-AUDIT22-001-T13).

The checker is in the private scaffold, so a stub stands for it. The tests cover
what the step does around it.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, step

STEP = "Dependabot policy"
SCRIPT = "check-dependabot-from.py"
REGISTRIES = "dependabot_registries.py"
SCRIPTS = Path(__file__).resolve().parent
PROFILE = "docs/guardrails/supply-chain/profile.thresholds.yml"
COPY = "_commondevops/scripts/supply-chain.profile.thresholds.yml"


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
    (tmp_path / COPY).write_text("dependency_update_cooldown_days: 7\n")
    for tool, body in (("python", 'exec sh "$@"'), ("pip", ":")):
        stub = tmp_path / ".ci-venv" / "bin" / tool
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
    return tmp_path


def checker(caller: Path, folder: str, status: int = 0, registries: int | None = 0) -> None:
    """Write stubs of the checker and, unless None, of the registry check.

    Each prints its path and argument and exits with the given status.
    """
    (caller / folder).mkdir(parents=True, exist_ok=True)
    (caller / folder / SCRIPT).write_text(f'echo "ran $0 $1"\nexit {status}\n')
    if registries is not None:
        (caller / folder / REGISTRIES).write_text(f'echo "ran $0 $1"\nexit {registries}\n')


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
    status, log = run(caller, SCRIPTS_DIR="tools")
    assert (status, log.splitlines()[-2:]) == (0, [f"ran {chosen}/{SCRIPT} .", f"ran {chosen}/{REGISTRIES} ."])


@pytest.mark.parametrize(("status", "registries", "code"), [(0, 0, 0), (1, 0, 1), (0, 1, 1)])
def test_either_check_fails_the_step(caller: Path, status: int, registries: int, code: int) -> None:
    """Both checks run, also after a finding of the first."""
    checker(caller, "scripts", status, registries)
    result, log = run(caller)
    assert result == code
    assert f"scripts/{REGISTRIES} ." in log


def test_a_checker_without_a_registry_check(caller: Path) -> None:
    """The log says that the registries were not checked."""
    checker(caller, "scripts", registries=None)
    status, log = run(caller)
    assert status == 0
    assert f"::notice::no {REGISTRIES} next to the checker" in log


def test_commondevops_is_not_searched(caller: Path) -> None:
    """The checker is the caller's, from its scaffold pin."""
    checker(caller, "_commondevops/scripts")
    assert run(caller)[0] == 1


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


def test_the_profile_of_commondevops_stands_in(caller: Path) -> None:
    """A caller without the guardrails pin gets the copy, and the log says so."""
    checker(caller, "scripts")
    status, log = run(caller)
    assert status == 0
    assert "::notice::the cooldown floor comes from commondevops's copy" in log
    assert (caller / PROFILE).read_text() == (caller / COPY).read_text()


def test_the_profile_of_the_caller_is_kept(caller: Path) -> None:
    """A checked-out pin wins."""
    checker(caller, "scripts")
    (caller / PROFILE).parent.mkdir(parents=True)
    (caller / PROFILE).write_text("dependency_update_cooldown_days: 3\n")
    status, log = run(caller)
    assert status == 0
    assert "cooldown floor" not in log
    assert (caller / PROFILE).read_text() == "dependency_update_cooldown_days: 3\n"


def test_the_copy_matches_the_pinned_cooldown() -> None:
    """The copy that stands in holds the value of the pinned guardrails (SC-DEP-006)."""
    copy = yaml.safe_load((SCRIPTS / "supply-chain.profile.thresholds.yml").read_text())
    assert copy["dependency_update_cooldown_days"] == 7
