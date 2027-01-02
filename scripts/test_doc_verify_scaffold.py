"""common-doc-verify with a private scaffold submodule (CMN-PRIVSUB-001)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import step

BOT = "dependabot[bot]"


def run(work: Path, name: str, **env: str) -> tuple[int, str, str]:
    """Run one step with sh, as the job does.

    Args:
        work: Caller folder.
        name: Start of the step name.
        env: Step environment.

    Returns:
        The exit status, the step outputs and the log.
    """
    output = work.parent / "output"
    output.write_text("")
    done = subprocess.run(
        ["sh", "-e", "-c", step("common-doc-verify.yml", "verify", name)],
        cwd=work,
        env={"PATH": "/usr/bin:/bin", "GITHUB_OUTPUT": str(output), **env},
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, output.read_text(), done.stdout + done.stderr


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A caller with a scaffold gitlink and no script of its own."""
    work = tmp_path / "caller"
    work.mkdir()
    for args in (["init", "-q"], ["update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},.github/scaffold"]):
        subprocess.run(["git", *args], cwd=work, check=True)
    identity = ["-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *identity, "commit", "-qm", "x"], cwd=work, check=True)
    return work


@pytest.mark.parametrize(
    ("token", "actor", "outputs"),
    [("true", "owner", "checkout=true\n"), ("false", "owner", ""), ("false", BOT, "left_out=true\n")],
)
def test_access_step(caller: Path, token: str, actor: str, outputs: str) -> None:
    """The token checks the scaffold out; only a Dependabot run without it leaves it out."""
    assert run(caller, "Decide how to read the scaffold", HAS_TOKEN=token, ACTOR=actor)[:2] == (0, outputs)


def test_caller_without_a_scaffold_sees_no_change(caller: Path) -> None:
    """A Dependabot run of a caller without the submodule leaves nothing out."""
    subprocess.run(["git", "rm", "-q", "--cached", ".github/scaffold"], cwd=caller, check=True)
    identity = ["-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *identity, "commit", "-qm", "y"], cwd=caller, check=True)
    assert run(caller, "Decide how to read the scaffold", HAS_TOKEN="false", ACTOR=BOT)[:2] == (0, "")


@pytest.mark.parametrize("name", ["Parse YAML manifests", "Lint relative markdown links"])
def test_step_without_the_scaffold(caller: Path, name: str) -> None:
    """Without the script the step fails and names the secret; a Dependabot run skips it."""
    status, _, log = run(caller, name, SCAFFOLD_LEFT_OUT="")
    assert status == 1
    assert "scaffold_token" in log
    status, _, log = run(caller, name, SCAFFOLD_LEFT_OUT="true")
    assert (status, "::notice::" in log) == (0, True)
