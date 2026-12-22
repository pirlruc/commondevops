"""Another ops repository runs the harness on its own workflows (CMN-HARNESS-002)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import caller_harness as ch
import pytest
import yaml

SHA = "a" * 40
CASES: dict[str, Any] = {
    "copy": {"good": "fixtures/app"},
    "files": {"README.md": "x"},
    "cases": {name: {"pass": {}, "fail": {}} for name in ("lint", "half")},
}


def workflow(root: Path, name: str, trigger: dict[str, Any]) -> None:
    """Write one workflow."""
    path = root / f".github/workflows/{name}.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({True: trigger, "jobs": {"x": {}}}))


@pytest.fixture(name="source")
def fixture_source(tmp_path: Path) -> ch.Source:
    """A repository with two reusable workflows and its own CI."""
    root = tmp_path / "source"
    for name in ("lint", "half"):
        workflow(root, name, {"workflow_call": {"inputs": {"devops_ref": {}}}})
    workflow(root, "ci", {"push": None})
    for folder in ("harness", "app"):
        (root / "fixtures" / folder).mkdir(parents=True)
    (root / "fixtures/app/app.txt").write_text("app")
    write_cases(root, CASES)
    ch.git(root, "init", "-q")
    ch.git(root, *ch.IDENTITY, "commit", "-q", "--allow-empty", "-m", "test: x")
    return ch.Source("o/source", root)


def write_cases(root: Path, data: dict[str, Any]) -> None:
    """Replace the case file."""
    (root / "fixtures/harness/cases.yml").write_text(yaml.safe_dump(data))


def test_a_workflow_without_a_case_stops_the_harness(source: ch.Source, capsys: pytest.CaptureFixture[str]) -> None:
    """Nothing is pushed for an incomplete list."""
    write_cases(source.root, {**CASES, "cases": {"half": {"pass": {}}, "gone": {"why": "x"}}})
    assert ch.main(["push", "--source", "o/source", "--root", str(source.root)]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "error: lint has no case",
        "error: gone is not a reusable workflow",
        "error: half needs pass and fail, or why",
    ]


def test_its_fixtures_and_its_pin_are_used(source: ch.Source, tmp_path: Path) -> None:
    """The pin input has another name there."""
    assert source.gaps() == []
    (tmp_path / "out").mkdir()
    ch.render(source, tmp_path / "out", SHA, "o/second")
    assert (tmp_path / "out/good/app.txt").read_text() == "app"
    job = ch.caller_workflow(source, SHA)["jobs"]["lint-pass"]
    assert job["uses"] == f"o/source/.github/workflows/lint.yml@{SHA}"
    assert job["with"] == {"devops_ref": SHA}


def test_the_strongest_level_of_each_scope_is_kept(tmp_path: Path) -> None:
    """A later read job does not take back an earlier write (CMN-HARNESS-003)."""
    root = tmp_path / "rel"
    path = root / ".github/workflows/release.yml"
    path.parent.mkdir(parents=True)
    jobs = {
        "publish": {"permissions": {"contents": "write", "id-token": "write"}},
        "verify": {"permissions": {"contents": "read", "packages": "read"}},
        "quiet": {"permissions": {"packages": "none", "actions": "none"}},
    }
    path.write_text(yaml.safe_dump({True: {"workflow_call": {}}, "jobs": jobs}))
    _, permissions = ch.Source("o/rel", root).interface("release")
    assert permissions == {"contents": "write", "id-token": "write", "packages": "read", "actions": "none"}
