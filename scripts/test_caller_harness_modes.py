"""Tests for named mode pairs in the caller harness (CMN-HARNESSMODE-001, CI-035)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import caller_harness as ch
import pytest
import yaml

SHA = "b" * 40
# Plain text: yaml.safe_dump would quote "on", and a real workflow reads it as True.
WORKFLOW = """\
on:
  workflow_call:
    inputs:
      mode:
        type: string
jobs:
  run:
    permissions:
      contents: read
    runs-on: ubuntu-24.04
"""


def _source(tmp_path: Path, cases: dict[str, Any]) -> ch.Source:
    """Write one reusable workflow and a case file, and return the source.

    Args:
        tmp_path (Path): Temporary repository root.
        cases (dict[str, Any]): The ``cases`` mapping.

    Returns:
        ch.Source: The repository under test.
    """
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "common-tool.yml").write_text(WORKFLOW, encoding="utf-8")
    harness = tmp_path / "fixtures" / "harness"
    harness.mkdir(parents=True)
    (harness / "cases.yml").write_text(yaml.safe_dump({"cases": cases}), encoding="utf-8")
    return ch.Source(repository="o/r", root=tmp_path)


def _calls(source: ch.Source) -> dict[str, Any]:
    """Return the caller jobs without the verdict.

    Args:
        source (ch.Source): The repository under test.

    Returns:
        dict[str, Any]: Caller jobs by name.
    """
    jobs = ch.caller_workflow(source, SHA)["jobs"]
    return {name: job for name, job in jobs.items() if name != "verdict"}


def test_two_named_pairs_render_four_calls_and_the_verdict_needs_them(tmp_path: Path) -> None:
    """Each mode gets its own pass and fail call, named after the mode.

    Args:
        tmp_path (Path): Temporary directory.
    """
    modes = {
        "gates": {"pass": {"mode": "gates"}, "fail": {"mode": "gates-bad"}},
        "scheduled": {"pass": {"mode": "scheduled"}, "fail": {"mode": "scheduled-bad"}},
    }
    source = _source(tmp_path, {"common-tool": {"modes": modes}})
    calls = _calls(source)
    assert list(calls) == ["tool-gates-pass", "tool-gates-fail", "tool-scheduled-pass", "tool-scheduled-fail"]
    assert calls["tool-scheduled-fail"]["with"] == {"mode": "scheduled-bad"}
    assert ch.caller_workflow(source, SHA)["jobs"]["verdict"]["needs"] == list(calls)
    assert source.gaps() == []


def test_the_old_shape_renders_unchanged(tmp_path: Path) -> None:
    """A case without modes keeps its job names.

    Args:
        tmp_path (Path): Temporary directory.
    """
    source = _source(tmp_path, {"common-tool": {"pass": {"mode": "a"}, "fail": {"mode": "b"}}})
    assert list(_calls(source)) == ["tool-pass", "tool-fail"]
    assert source.gaps() == []


@pytest.mark.parametrize(
    ("case", "gap"),
    [
        ({"modes": {"gates": {"pass": {"mode": "a"}}}}, "common-tool-gates needs pass and fail, or why"),
        ({"modes": {"gates": None}}, "common-tool-gates needs pass and fail, or why"),
        ({"modes": {}}, "common-tool has an empty modes mapping"),
        ({"modes": ["gates"]}, "common-tool has an empty modes mapping"),
        ({"pass": {"mode": "a"}}, "common-tool needs pass and fail, or why"),
    ],
)
def test_a_half_or_empty_pair_is_a_gap(tmp_path: Path, case: dict[str, Any], gap: str) -> None:
    """A mode without both calls and without a reason fails the check (CI-035).

    Args:
        tmp_path (Path): Temporary directory.
        case (dict[str, Any]): The case.
        gap (str): The expected gap line.
    """
    assert _source(tmp_path, {"common-tool": case}).gaps() == [gap]


def test_a_mode_with_a_reason_may_have_one_call(tmp_path: Path) -> None:
    """A why covers a mode that cannot have both calls.

    Args:
        tmp_path (Path): Temporary directory.
    """
    modes = {"gates": {"pass": {"mode": "a"}, "why": "a fail call would push an image"}}
    source = _source(tmp_path, {"common-tool": {"modes": modes}})
    assert source.gaps() == []
    assert list(_calls(source)) == ["tool-gates-pass"]
