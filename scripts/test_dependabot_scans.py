"""A Dependabot pull request is still scanned (CMN-DEPBOTSKIP-001, CI-024).

The caller harness runs on a push, so it cannot have a Dependabot author. These
tests evaluate the conditions of the two workflows with that author instead.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import actions_expr
import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
SCANS = {
    "common-secrets-sast.yml": ("secrets-sast", {"gitleaks", "semgrep"}),
    "common-infra-lint.yml": ("lint", {"actionlint", "zizmor", "shellcheck", "hadolint"}),
    "common-supply-chain.yml": ("supply-chain", {"Grype (SBOM)", "Trivy (directory or SBOM)"}),
}
SUMMARY = "Say which token a Dependabot run uses"


def load(name: str) -> dict[Any, Any]:
    """Return one parsed workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8")))


PRIVATE = "ghcr.io/pirlruc/ci-lint@sha256:" + "0" * 64
PUBLIC = "ghcr.io/catthehacker/ubuntu:act-24.04@sha256:" + "0" * 64


def contexts(login: str, image: str = PUBLIC) -> dict[str, Any]:
    """Return the contexts of a pull request by ``login`` that passes ``image``."""
    return {
        "github": {"event": {"pull_request": {"user": {"login": login}}}},
        "inputs": {"container_image": image},
    }


@pytest.mark.parametrize("name", SCANS)
def test_both_secrets_fall_back_to_the_job_token(name: str) -> None:
    """A Dependabot run has no secret, so the login and the checkout need a fallback."""
    job = load(name)["jobs"][SCANS[name][0]]
    assert job["container"]["credentials"]["password"] == "${{ secrets.container_token || github.token }}"
    tokens = [step["with"]["token"] for step in job["steps"] if "token" in step.get("with", {})]
    assert tokens == ["${{ secrets.checkout_token || github.token }}"]


@pytest.mark.parametrize("name", SCANS)
@pytest.mark.parametrize(
    ("login", "image", "runs"),
    [
        ("dependabot[bot]", PUBLIC, True),
        ("dependabot[bot]", PRIVATE, False),
        ("dependabot[bot]", PRIVATE.upper(), False),
        ("maintainer", PRIVATE, True),
        ("maintainer", PUBLIC, True),
    ],
)
def test_only_a_private_image_skips_dependabot(name: str, login: str, image: str, runs: bool) -> None:
    """Only an image that needs container_token keeps a Dependabot run from starting."""
    job = load(name)["jobs"][SCANS[name][0]]
    assert bool(actions_expr.evaluate(job["if"], contexts(login, image))) is runs


@pytest.mark.parametrize("name", SCANS)
def test_the_default_image_is_the_private_one(name: str) -> None:
    """A caller that passes no image keeps the old skip, so it cannot fail at container start."""
    # PyYAML reads the key `on` as true.
    default = load(name)[True]["workflow_call"]["inputs"]["container_image"]["default"]
    job = load(name)["jobs"][SCANS[name][0]]
    assert actions_expr.evaluate(job["if"], contexts("dependabot[bot]", default)) is False


@pytest.mark.parametrize("name", SCANS)
def test_no_step_condition_drops_a_scan(name: str) -> None:
    """No scan step looks at the author."""
    job_name, scans = SCANS[name]
    job = load(name)["jobs"][job_name]
    steps = {step.get("name"): step for step in job["steps"]}
    assert scans <= set(steps)
    for scan in scans:
        assert "if" not in steps[scan]


@pytest.mark.parametrize("name", SCANS)
@pytest.mark.parametrize("login", ["dependabot[bot]", "maintainer"])
def test_only_dependabot_gets_the_summary_line(name: str, login: str) -> None:
    """A run with its secrets says nothing about them."""
    steps = {step.get("name"): step for step in load(name)["jobs"][SCANS[name][0]]["steps"]}
    assert bool(actions_expr.evaluate(steps[SUMMARY]["if"], contexts(login))) is (login == "dependabot[bot]")


@pytest.mark.parametrize("name", SCANS)
def test_the_summary_says_what_was_left_out(name: str, tmp_path: Path) -> None:
    """The run names the secrets that the job token replaced."""
    steps = {step.get("name"): step for step in load(name)["jobs"][SCANS[name][0]]["steps"]}
    summary = tmp_path / "summary.md"
    env = {"PATH": os.environ["PATH"], "GITHUB_STEP_SUMMARY": str(summary)}
    subprocess.run(["bash", "-c", steps[SUMMARY]["run"]], env=env, check=True)
    text = summary.read_text(encoding="utf-8")
    assert "container_token" in text
    assert "checkout_token" in text


def test_no_caller_here_skips_the_scans() -> None:
    """A condition on the calling job would skip the scans again."""
    found = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for job_name, job in load(path.name)["jobs"].items():
            if str(job.get("uses", "")).rsplit("/", 1)[-1].split("@")[0] in SCANS:
                found.append(job_name)
                assert "dependabot" not in str(job.get("if", "")), f"{path.name}: {job_name}"
    assert found


def test_no_workflow_names_a_dependabot_secret() -> None:
    """A Dependabot run works with the job token only."""
    for path in sorted(WORKFLOWS.glob("*.yml")):
        assert "secrets.DEPENDABOT" not in path.read_text(encoding="utf-8"), path.name
