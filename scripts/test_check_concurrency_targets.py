"""Tests for target inputs and dispatch branches in concurrency groups (CI-058)."""

from __future__ import annotations

import check_concurrency_groups as ccg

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


def test_a_list_that_replaces_the_target_is_in_the_group() -> None:
    """Two calls with other dockerfiles share the default dockerfile, so one was cancelled."""
    inputs = "      dockerfile:\n        type: string\n      dockerfiles:\n        type: string\n"
    group = "call-${{ github.workflow }}-${{ github.ref }}-${{ inputs.dockerfile }}"
    text = REUSABLE.format(extra=inputs, group=group)
    assert ccg.problems(text, "demo.yml") == ["demo.yml: call-side group is missing inputs.dockerfiles"]
    for more in ("dockerfiles", "concurrency_suffix"):
        fixed = REUSABLE.format(extra=inputs, group=f"{group}-${{{{ inputs.{more} }}}}")
        assert ccg.problems(fixed, "demo.yml") == []
