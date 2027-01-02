"""A step that Dependabot leaves out is named in the job summary (CMN-BOTCHECKS-001).

The steps that need the private guardrails pin are skipped for Dependabot. One
more step of the same job says so, and names the secret (CI-024).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from dependabot_conditions import BOT, PERSON, job, value
from release_steps import run


@pytest.mark.parametrize(
    ("name", "left_out"),
    [("common-scaffold-verify.yml", "deviation file was not compared with the pack and the language pack check"), ("common-ansible-verify.yml", "docs/guardrails")],
)
def test_only_dependabot_is_told(tmp_path: Path, name: str, left_out: str) -> None:
    """The line names what did not run and the secret, and a person gets none."""
    steps = job(name, "verify")["steps"]
    told = next(item for item in steps if item.get("name") == "Say what a Dependabot run leaves out")
    inputs = {"checkout_guardrails": True}
    assert [bool(value(told["if"], login, inputs=inputs)) for login in (BOT, PERSON)] == [True, False]

    summary = tmp_path / "summary"
    assert run(tmp_path, told["run"], GITHUB_STEP_SUMMARY=str(summary))[0] == 0
    text = summary.read_text(encoding="utf-8")
    assert left_out in text
    assert "the secret packs_token" in text


def test_ansible_without_the_checkout_says_nothing() -> None:
    """A caller that wants no guardrails loses nothing."""
    steps = job("common-ansible-verify.yml", "verify")["steps"]
    told = next(item for item in steps if item.get("name") == "Say what a Dependabot run leaves out")
    assert not value(told["if"], BOT, inputs={"checkout_guardrails": False})
