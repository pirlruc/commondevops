"""Tests for the reusable concurrency group check."""

from __future__ import annotations

from pathlib import Path

import check_concurrency_groups as ccg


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


def test_skips_a_caller_workflow() -> None:
    """A workflow without workflow_call is not a reusable."""
    assert ccg.problems("on:\n  push:\n", "caller.yml") == []


REUSABLE = """name: "Demo (reusable)"
on:
  workflow_call:
    inputs:
      blocking:
        type: boolean
{extra}
concurrency:
  group: {group}
  cancel-in-progress: true
"""


def test_a_target_input_needs_a_discriminator() -> None:
    """Two calls with different targets must not share a group."""
    target = "      dockerfile:\n        type: string\n"
    shared = "call-${{ github.workflow }}-${{ github.ref }}"
    text = REUSABLE.format(extra=target, group=shared)
    assert ccg.problems(text, "demo.yml") == [
        "demo.yml: call-side group is missing an inputs term for the target (dockerfile)"
    ]
    split = REUSABLE.format(extra=target, group=shared + "-${{ inputs.dockerfile }}")
    assert ccg.problems(split, "demo.yml") == []
    assert ccg.problems(REUSABLE.format(extra="", group=shared), "demo.yml") == []


def test_the_dispatch_branch_names_its_own_workflow() -> None:
    """A called workflow sees the workflow_dispatch event of its caller."""
    group = (
        "${{{{ github.event_name == 'workflow_dispatch'{own}"
        " && format('d-{{0}}-{{1}}', github.workflow, github.ref)"
        " || format('c-{{0}}-{{1}}', github.workflow, github.ref) }}}}"
    )
    loose = REUSABLE.format(extra="", group=group.format(own=""))
    assert ccg.problems(loose, "demo.yml") == [
        "demo.yml: the dispatch branch does not compare github.workflow with the workflow name"
    ]
    own = " && github.workflow == 'Demo (reusable)'"
    assert ccg.problems(REUSABLE.format(extra="", group=group.format(own=own)), "demo.yml") == []
    unnamed = loose.replace('name: "Demo (reusable)"\n', "")
    assert len(ccg.problems(unnamed, "demo.yml")) == 1
