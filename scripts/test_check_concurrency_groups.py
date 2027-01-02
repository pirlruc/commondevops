"""Tests for the reusable concurrency group check."""

from __future__ import annotations

from pathlib import Path

import check_concurrency_groups as ccg
import pytest


def test_call_side_uses_the_last_format() -> None:
    """The dispatch format does not hide a call group that omits the workflow."""
    group = """on:
  workflow_call:
concurrency:
  group: >-
    ${{ format('dispatch-{0}-{1}', github.workflow, github.ref)
        || format('call-x-{0}', github.ref) }}
  cancel-in-progress: true
"""
    assert ccg.problems(group, "demo.yml") == [
        "demo.yml: call-side group is missing github.workflow"
    ]
    no_ref = group.replace("github.ref) }}", "github.workflow) }}")
    assert any("github.ref" in item for item in ccg.problems(no_ref, "demo.yml"))


def test_accepts_workflow_and_ref_and_rejects_run_id(tmp_path: Path) -> None:
    """A caller-scoped group passes. github.run_id fails."""
    good = """
on:
  workflow_call:
concurrency:
  group: call-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
"""
    assert ccg.problems(good, "good.yml") == []
    bad = good.replace("github.ref", "github.run_id")
    assert any("run_id" in item for item in ccg.problems(bad, "bad.yml"))
    missing = "on:\n  workflow_call:\njobs: {}\n"
    assert ccg.problems(missing, "none.yml") == [
        "none.yml: reusable workflow has no concurrency group"
    ]
    (tmp_path / "good.yml").write_text(good, encoding="utf-8")
    assert ccg.main(["check", str(tmp_path)]) == 0
    (tmp_path / "bad.yml").write_text(bad, encoding="utf-8")
    assert ccg.main(["check", str(tmp_path)]) == 1


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("on: push\njobs: {a: {}}\n", "caller.yml: caller workflow has no concurrency group for: a"),
        (
            "on: [push]\njobs:\n  a: {concurrency: x}\n  b: {}\n",
            "caller.yml: caller workflow has no concurrency group for: b",
        ),
        ("on: push\n", "caller.yml: caller workflow has no concurrency group"),
        (
            "on: push\nconcurrency: {group: 'a-${{ github.run_id }}'}\njobs: {a: {}}\n",
            "caller.yml: concurrency group uses github.run_id",
        ),
        (
            "on: push\njobs:\n  a: {concurrency: '${{ github.run_id }}'}\n",
            "caller.yml: concurrency group uses github.run_id",
        ),
        ("on: push\njobs: [\n", "caller.yml: not YAML"),
    ],
)
def test_a_caller_workflow_needs_a_group(text: str, found: str) -> None:
    """CI-002 covers the workflows that no other one calls."""
    [problem] = ccg.problems(text, "caller.yml")
    assert problem.startswith(found)


@pytest.mark.parametrize(
    "text",
    ["on: push\nconcurrency: ci-${{ github.ref }}\njobs: {a: {}}\n", "on: push\njobs:\n  a: {concurrency: x}\n"],
)
def test_a_caller_with_a_group_passes(text: str) -> None:
    """One group for the run, or one for each job."""
    assert ccg.problems(text, "caller.yml") == []


def test_a_folder_without_workflows_fails(tmp_path: Path) -> None:
    """A wrong path has nothing to check, which is not a pass (CI-035)."""
    assert ccg.main(["x", str(tmp_path / "typo")]) == 1
    assert ccg.main(["x", str(tmp_path)]) == 1


def test_the_long_file_suffix_is_read(tmp_path: Path) -> None:
    """GitHub also runs workflows that end in .yaml."""
    (tmp_path / "w.yaml").write_text("on:\n  workflow_call:\njobs: {}\n")
    assert ccg.main(["x", str(tmp_path)]) == 1
