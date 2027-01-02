"""The action gets no deny list, and no input exempts a package (CMN-DEPLICENSE-001)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import dependency_licenses as dl
import pytest
import yaml
from release_steps import WORKFLOWS, run, step, workspace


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


def test_no_checkout_takes_a_ref() -> None:
    """CodeQL reads a checkout with a ref in a pull request job as the pull request head."""
    steps = review()["jobs"]["review"]["steps"]
    checkouts = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
    assert [step.get("with", {}).get("ref") for step in checkouts] == [None]


JOB = '{"workflow_sha": "%s", "workflow_repository": "o/commondevops"}' % ("a" * 40)


def fetch(tmp_path: Path, job: str, fail: str = "") -> tuple[int, str]:
    """Run the fetch step with a stub gh."""
    work = workspace(tmp_path)
    script = step("common-dependency-review.yml", "review", "Fetch the scripts of this workflow")
    return run(work, script, JOB=job, PIN="a" * 40, FAIL=fail)


def test_the_scripts_come_from_the_commit_of_this_workflow(tmp_path: Path) -> None:
    """The script, the matcher it imports and the id list, at the pin (CI-034)."""
    code, log = fetch(tmp_path, JOB)
    assert code == 0
    assert [line.split()[-1] for line in log.splitlines()] == [
        f"repos/o/commondevops/contents/scripts/{name}?ref={'a' * 40}"
        for name in ("dependency_licenses.py", "license_gate.py", "spdx-license-ids.txt")
    ]
    assert (tmp_path / "_commondevops" / "scripts" / "license_gate.py").exists()
    assert Path(dl.__file__).name == "dependency_licenses.py"


@pytest.mark.parametrize("job", ['{"workflow_sha": "x"}', '{"workflow_repository": "o/r x"}'])
def test_an_unnamed_repository_stops_the_fetch(tmp_path: Path, job: str) -> None:
    """Without the repository of this workflow nothing is fetched."""
    assert fetch(tmp_path, job) == (1, "")


def test_a_failed_fetch_stops_the_job(tmp_path: Path) -> None:
    """A missing file is not read as an empty script."""
    assert fetch(tmp_path, JOB, fail="api")[0] == 1
