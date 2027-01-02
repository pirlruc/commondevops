"""The action gets no deny list, and no input exempts a package (CMN-DEPLICENSE-001)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import dependency_licenses as dl
import yaml
from release_steps import WORKFLOWS


def review() -> dict[str, Any]:
    """Return the parsed workflow."""
    return dict(yaml.safe_load((WORKFLOWS / "common-dependency-review.yml").read_text(encoding="utf-8")))


def test_the_action_does_not_get_the_deny_list() -> None:
    """The action reads GPL-2.0-or-later as a match of GPL-2.0-only."""
    steps = review()["jobs"]["review"]["steps"]
    action = next(step for step in steps if "dependency-review-action" in step.get("uses", ""))
    assert "deny-licenses" not in action["with"]
    compare = next(step for step in steps if step.get("name") == "Denied licenses")
    assert compare["env"]["DENY_LICENSES"] == "${{ inputs.deny_licenses }}"
    assert compare["if"] == "${{ !cancelled() && inputs.deny_licenses != '' }}"


def test_no_input_exempts_a_package() -> None:
    """A caller cannot leave a package out without a recorded reason."""
    workflow = review()
    assert set(workflow[True]["workflow_call"]["inputs"]) == {
        "fail_on_severity", "deny_licenses", "allow_licenses", "runs_on",
    }
    text = (WORKFLOWS / "common-dependency-review.yml").read_text(encoding="utf-8")
    # The two ways the action itself can leave a package out of the license check.
    assert "allow-dependencies-licenses" not in text
    assert "config-file" not in text


def test_the_script_runs_as_it_is_checked_out() -> None:
    """The sparse checkout lists the script and the matcher that it imports."""
    steps = review()["jobs"]["review"]["steps"]
    checkout = next(step for step in steps if step.get("with", {}).get("path") == "_commondevops")
    assert checkout["with"]["sparse-checkout"].split() == [
        "scripts/dependency_licenses.py", "scripts/license_gate.py", "scripts/spdx-license-ids.txt",
    ]
    assert Path(dl.__file__).name == "dependency_licenses.py"
