"""A job is not skipped as a whole when Dependabot lacks nothing that it needs (CI-024)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import actions_expr
import pytest
import yaml
from release_steps import WORKFLOWS, run, step, stub

CONTRACT = "common-client-contract.yml"
BOT, PERSON = "dependabot[bot]", "maintainer"


def job(name: str, job_id: str) -> dict[str, Any]:
    """Return one job of a workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))["jobs"][job_id])


def value(source: str, login: str, **contexts: Any) -> Any:
    """Evaluate a condition or a ``${{ }}`` value for a pull request by ``login``."""
    text = source.strip().removeprefix("${{").removesuffix("}}")
    github = {"event": {"pull_request": {"user": {"login": login}}}}
    return actions_expr.evaluate(text, {"github": github, **contexts})


def contract_step(name: str) -> dict[str, Any]:
    """Return the step of the contract job whose name starts with ``name``."""
    return next(item for item in job(CONTRACT, "contract")["steps"] if item.get("name", "").startswith(name))


@pytest.mark.parametrize("login", [BOT, PERSON])
@pytest.mark.parametrize("wanted", [True, False])
def test_codeql_runs_for_every_author(login: str, wanted: bool) -> None:
    """A pull request run can upload its results with the job token."""
    condition = job("common-codeql.yml", "analyze")["if"]
    assert bool(value(condition, login, inputs={"run_codeql": wanted})) is wanted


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


def pull(tmp_path: Path, dependabot: str, generator: str, fail: bool) -> tuple[int, str, str, str]:
    """Run the login step without a token, with a docker stub whose pull can fail."""
    (tmp_path / "bin").mkdir()
    stub(tmp_path / "bin", "docker", 'echo "docker $1" >> "$LOG"\n[ "$PULL" != fail ]')
    output, summary = tmp_path / "output", tmp_path / "summary"
    output.write_text("")
    summary.write_text("")
    env = {"TOKEN": "", "REGISTRY": "ghcr.io", "REGISTRY_USER": "u", "IMAGE": "i", "GENERATOR": generator}
    env |= {"DEPENDABOT": dependabot, "PULL": "fail" if fail else ""}
    script = step(CONTRACT, "contract", "Registry login")
    code, log = run(tmp_path, script, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary), **env)
    return code, log, output.read_text(), summary.read_text()


def test_a_private_generator_image_leaves_the_generation_out(tmp_path: Path) -> None:
    """The job goes on and the summary names the secret."""
    code, _, output, summary = pull(tmp_path, "true", "gen", True)
    assert (code, output) == (0, "ready=false\n")
    assert "container_token" in summary


@pytest.mark.parametrize(
    ("dependabot", "generator", "fail", "pulled"),
    [("true", "gen", False, True), ("false", "gen", True, False), ("true", "", True, False)],
)
def test_the_generation_stays_in_otherwise(
    tmp_path: Path, dependabot: str, generator: str, fail: bool, pulled: bool
) -> None:
    """Only a Dependabot run with a generator tries the pull."""
    code, log, output, summary = pull(tmp_path, dependabot, generator, fail)
    assert (code, output, summary) == (0, "", "")
    assert ("docker pull" in log) is pulled


@pytest.mark.parametrize("name", ["Generate the client", "The committed client"])
@pytest.mark.parametrize(("ready", "runs"), [("false", False), ("", True)])
def test_the_generation_follows_the_image(name: str, ready: str, runs: bool) -> None:
    """A step that cannot pull its image does not run."""
    found = contract_step(name)["if"]
    steps = {"image": {"outputs": {"ready": ready}}}
    assert bool(value(found, BOT, inputs={"generator_command": "gen"}, steps=steps)) is runs
