"""Without contract_token, a Dependabot run still compares the files with the lock (CI-024)."""

from __future__ import annotations

from pathlib import Path

import pytest
from dependabot_conditions import BOT, CONTRACT, PERSON, contract_step, job, value
from release_steps import run, step, stub


def test_the_contract_job_runs_for_every_author() -> None:
    """The condition is on the steps."""
    assert "if" not in job(CONTRACT, "contract")


@pytest.mark.parametrize(
    ("login", "lock", "token", "left_out"),
    [(BOT, "lock.json", "", True), (BOT, "lock.json", "t", False), (BOT, "", "", False), (PERSON, "lock.json", "", False)],
)
def test_the_release_is_left_out_only_without_the_token(login: str, lock: str, token: str, left_out: bool) -> None:
    """A Dependabot secret of that name is used."""
    source = job(CONTRACT, "contract")["env"]["LOCK_LEFT_OUT"]
    assert bool(value(source, login, inputs={"lock": lock}, secrets={"contract_token": token})) is left_out


@pytest.mark.parametrize(("left_out", "code"), [("true", 0), ("false", 1)])
def test_a_missing_token_fails_the_inputs_only_when_it_is_expected(tmp_path: Path, left_out: str, code: int) -> None:
    """A person who forgets the secret still gets an error."""
    (tmp_path / "bin").mkdir()
    env = {"LOCK": "lock.json", "GENERATOR": "", "CLIENT_PATH": "", "IMAGE": "", "HAS_TOKEN": "false"}
    assert run(tmp_path, str(contract_step("Check the inputs")["run"]), LOCK_LEFT_OUT=left_out, **env)[0] == code


@pytest.mark.parametrize(("left_out", "release"), [("true", False), ("false", True)])
def test_the_files_are_compared_with_the_lock_without_the_token(tmp_path: Path, left_out: str, release: bool) -> None:
    """The comparison with the committed lock needs no network."""
    (tmp_path / "bin").mkdir()
    stub(tmp_path / "bin", "python3", 'echo "$*" >> "$LOG"')
    summary = tmp_path / "summary"
    summary.write_text("")
    script = step(CONTRACT, "contract", "Contract files match")
    code, log = run(tmp_path, script, LOCK="lock.json", LOCK_LEFT_OUT=left_out, GITHUB_STEP_SUMMARY=str(summary))
    assert (code, "--lock lock.json check" in log, "--release" in log) == (0, True, release)
    assert ("contract_token" in summary.read_text()) is not release


@pytest.mark.parametrize(("left_out", "runs"), [("true", False), ("false", True)])
def test_the_newest_release_is_read_only_with_the_token(left_out: str, runs: bool) -> None:
    """The lookup has no offline form."""
    condition = contract_step("The lock is the newest")["if"]
    assert bool(value(condition, BOT, inputs={"lock": "lock.json"}, env={"LOCK_LEFT_OUT": left_out})) is runs
