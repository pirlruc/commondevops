"""A private commondevops stays readable, and an unused ref only warns (CMN-BUG-12)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step


def parsed(name: str) -> dict:
    """Read one workflow."""
    return yaml.safe_load((WORKFLOWS / name).read_text())


def test_the_checkout_takes_checkout_token() -> None:
    """The secret stays optional, so a public caller passes nothing."""
    workflow = parsed("common-python-scripts-test.yml")
    assert workflow[True]["workflow_call"]["secrets"]["checkout_token"] == {"required": False}
    steps = workflow["jobs"]["scripts"]["steps"]
    checkout = next(item for item in steps if item.get("name") == "Checkout the scripts of this workflow")
    assert checkout["with"]["token"] == "${{ secrets.checkout_token || github.token }}"


@pytest.mark.parametrize("value", ["", "v1.2.3"])
def test_scripts_ref_is_accepted_and_ignored(tmp_path: Path, value: str) -> None:
    """A caller that still passes it gets a warning, and one that does not passes (CI-070)."""
    script = step("common-ansible-verify.yml", "verify", "Warn about scripts_ref")
    assert run(tmp_path, script, SCRIPTS_REF=value)[0] == 0
    assert "scripts_ref" in parsed("common-ansible-verify.yml")[True]["workflow_call"]["inputs"]
