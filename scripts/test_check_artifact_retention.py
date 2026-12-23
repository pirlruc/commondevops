"""Tests for the artifact retention rule (CI-041)."""

from __future__ import annotations

from pathlib import Path

import check_artifact_retention as car
import pytest
import yaml


def repository(root: Path, retention: object, default: object = None, folder: str = "workflows") -> Path:
    """A repository with one upload step in a workflow or an action."""
    step = {"uses": "actions/upload-artifact@v7", "with": {} if retention is None else {"retention-days": retention}}
    steps = [{"run": "true"}, step]
    inputs = {"days": {"default": default}}
    flow = {"on": {"workflow_call": {"inputs": inputs}}, "jobs": {"test": {"steps": steps}}}
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text(yaml.safe_dump({"on": "push", "jobs": {"a": {"uses": "./x"}}}))
    if folder == "actions":
        (root / ".github" / "actions" / "x").mkdir(parents=True)
        (root / ".github" / "actions" / "x" / "action.yml").write_text(yaml.safe_dump({"inputs": inputs, "runs": {"steps": steps}}))
    else:
        (root / ".github" / "workflows" / "call.yml").write_text(yaml.safe_dump(flow))
    return root


@pytest.mark.parametrize("folder", ["workflows", "actions"])
@pytest.mark.parametrize(
    ("retention", "default", "text"),
    [
        (1, None, "ok (1 uploads, at most 1 day(s))"),
        ("${{ inputs.days }}", 1, "ok (1 uploads"),
        (7, None, "retention-days is 7 days, more than 1 (CI-041)"),
        ("${{ inputs.days }}", 7, "the default of the input days is 7 days, more than 1"),
        (None, None, "the repository default applies"),
        (0, None, "the repository default applies"),
        ("${{ inputs.other }}", 1, "the default of the input other has no number of days"),
        ("${{ github.run_number }}", 1, "retention-days has no number of days"),
    ],
)
def test_the_retention_is_compared_with_the_profile(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], folder: str, retention: object, default: object, text: str
) -> None:
    """A literal, an input default, and a missing value count."""
    code = car.main([str(repository(tmp_path, retention, default, folder))])
    output = capsys.readouterr().out
    assert text in output
    assert code == (0 if " ok " in output else 1)


@pytest.mark.parametrize(("key", "code"), [(car.KEY, 0), ("other", 1)])
def test_a_recorded_deviation_raises_the_limit(tmp_path: Path, key: str, code: int) -> None:
    """The entry names the id and the key."""
    repository(tmp_path, 14)
    (tmp_path / "docs").mkdir()
    entry = {"deviations": [{"id": "CI-041", "key": key, "repo_value": 14}]}
    (tmp_path / "docs" / "guardrail-deviations.yml").write_text(yaml.safe_dump(entry))
    assert car.main([str(tmp_path)]) == code


def test_no_workflow_is_an_error(tmp_path: Path) -> None:
    """An empty folder is not a pass (CI-035)."""
    assert car.main([str(tmp_path)]) == 1


def test_this_repository_passes() -> None:
    """The rule holds for its own workflows."""
    assert car.main([str(Path(__file__).resolve().parents[1])]) == 0
