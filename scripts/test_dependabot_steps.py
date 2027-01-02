"""A Dependabot pull request leaves out only the step whose secret is missing (CI-024)."""

from __future__ import annotations

from pathlib import Path

import actions_expr
import pytest
import yaml
from release_steps import WORKFLOWS, run, step

JOBS = {"common-policy.yml": "policy", "common-tofu-verify.yml": "verify", "common-sops-verify.yml": "verify"}


@pytest.mark.parametrize("name", JOBS)
def test_the_job_runs_for_every_author(name: str) -> None:
    """The condition is on the steps."""
    assert "if" not in yaml.safe_load((WORKFLOWS / name).read_text())["jobs"][JOBS[name]]


def pull(tmp_path: Path, name: str, dependabot: str, fail: bool) -> tuple[int, str, str, str]:
    """Run the login step with a docker stub whose pull can fail."""
    (tmp_path / "bin").mkdir()
    stub = tmp_path / "bin" / "docker"
    stub.write_text('#!/bin/sh\necho "docker $1" >> "$LOG"\n[ "$1" != pull ] || [ "$PULL" != fail ]\n')
    stub.chmod(0o755)
    output, summary = tmp_path / "output", tmp_path / "summary"
    output.write_text("")
    summary.write_text("")
    env = {"GHCR_TOKEN": "t", "GHCR_USER": "u", "IMAGE": "i", "DEPENDABOT": dependabot, "PULL": "fail" if fail else ""}
    script = step(name, JOBS[name], "Log in to GHCR")
    code, log = run(tmp_path, script, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary), **env)
    return code, log, output.read_text(), summary.read_text()


@pytest.mark.parametrize("name", ["common-tofu-verify.yml", "common-sops-verify.yml"])
@pytest.mark.parametrize(("dependabot", "fail"), [("false", False), ("false", True), ("true", False)])
def test_an_image_that_can_be_pulled_is_used(tmp_path: Path, name: str, dependabot: str, fail: bool) -> None:
    """Only a Dependabot run tries the pull first."""
    code, log, output, summary = pull(tmp_path, name, dependabot, fail)
    assert (code, output, summary) == (0, "", "")
    assert ("docker pull" in log) is (dependabot == "true")


@pytest.mark.parametrize("name", ["common-tofu-verify.yml", "common-sops-verify.yml"])
def test_a_private_image_leaves_the_check_out_and_names_the_secret(tmp_path: Path, name: str) -> None:
    """The job passes and the summary says what did not run."""
    code, _, output, summary = pull(tmp_path, name, "true", True)
    assert (code, output) == (0, "ready=false\n")
    assert "container_token" in summary


@pytest.mark.parametrize(
    ("name", "gate", "env"),
    [
        ("common-tofu-verify.yml", "Gate", {"OUTCOME": "skipped", "TEST_OUTCOME": "skipped"}),
        ("common-sops-verify.yml", "Gate", {"OUTCOME": "skipped"}),
    ],
)
def test_the_gate_accepts_only_the_announced_skip(tmp_path: Path, name: str, gate: str, env: dict[str, str]) -> None:
    """A step that was skipped for another reason still fails."""
    script = step(name, "verify", gate)
    assert run(tmp_path, script, ADVISORY="false", LEFT_OUT="true", **env)[0] == 0
    assert run(tmp_path, script, ADVISORY="false", LEFT_OUT="false", **env)[0] == 1


@pytest.mark.parametrize(("left_out", "code"), [("true", 0), ("false", 1)])
def test_policy_with_only_the_secret_check_passes_for_dependabot(tmp_path: Path, left_out: str, code: int) -> None:
    """Otherwise every check off is still a failure (CI-035)."""
    script = step("common-policy.yml", "policy", "Gate")
    results = "workflow_policy=skipped guardrails=skipped ignore_horizon=skipped"
    assert run(tmp_path, script, RESULTS=results, LEFT_OUT=left_out)[0] == code


@pytest.mark.parametrize(("login", "token", "left_out"), [("dependabot[bot]", "", True), ("dependabot[bot]", "t", False), ("person", "", False)])
def test_policy_leaves_the_dates_out_only_without_the_token(login: str, token: str, left_out: bool) -> None:
    """A Dependabot secret of that name is used."""
    source = yaml.safe_load((WORKFLOWS / "common-policy.yml").read_text())["jobs"]["policy"]["env"]["LEFT_OUT"]
    contexts = {
        "inputs": {"run_ignore_horizon": True},
        "github": {"event": {"pull_request": {"user": {"login": login}}}},
        "secrets": {"guardrails_token": token},
    }
    assert bool(actions_expr.evaluate(source.strip().removeprefix("${{").removesuffix("}}"), contexts)) is left_out
