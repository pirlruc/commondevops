"""A generator image that a Dependabot run cannot pull leaves out only the generation (CI-024)."""

from __future__ import annotations

from pathlib import Path

import pytest
from dependabot_conditions import BOT, CONTRACT, contract_step, value
from release_steps import run, step, stub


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
