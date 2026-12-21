"""The local runner finds the jobs of a caller workflow and names the rest.

A job that cannot run on this machine is a gap in the local result. The list of
gaps has to be complete, or a green local run says more than it proved.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from local_repos import github
from local_workflows import caller_file, create
from ops_local_plan import Planner
from ops_local_tree import git


@pytest.fixture
def repos(tmp_path: Path) -> tuple[Path, Path, str]:
    """A caller, the tool repository, and the pinned commit."""
    return create(tmp_path)


def test_every_job_runs_or_is_named(repos: tuple[Path, Path, str]) -> None:
    """A job is never left out in silence. A false condition is no gap."""
    root, tools, sha = repos
    planner = Planner(root, tools, github(sha))
    jobs = list(planner.jobs(root / ".github/workflows/ci.yml", root, {}))
    assert [job.name for job in jobs] == ["ops / say"]
    assert planner.not_run == [
        "ops / scan: uses org/scan-action",
        "ops / swift: uses swift:6",
        "ops / text: uses debian:13",
        "ops / put: has a write scope",
        "ops / mac: needs another runner",
        "ops / many: uses a matrix",
        "ops / last: needs the result of another job",
        "other: calls org/repo/.github/workflows/y.yml",
        "after: needs another job or a matrix",
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (caller_file("c" * 40), "this checkout is another commit"),
        ("jobs: {a: {uses: ./.github/workflows/ci2.yml, with: {typo: 1}}}", "unknown inputs: typo"),
    ],
)
def test_a_wrong_pin_or_input_is_an_error(repos: tuple[Path, Path, str], text: str, message: str) -> None:
    """The run would not show what CI does."""
    root, tools, sha = repos
    (root / ".github/workflows/ci.yml").write_text(text)
    (root / ".github/workflows/ci2.yml").write_text("on: {workflow_call: }\njobs: {}\n")
    with pytest.raises(ValueError, match=message):
        list(Planner(root, tools, github(sha)).jobs(root / ".github/workflows/ci.yml", root, {}))


def test_the_job_context_names_the_repository_of_the_workflow(repos: tuple[Path, Path, str]) -> None:
    """A reusable workflow checks its own scripts out at this commit (CI-034)."""
    root, tools, sha = repos
    planner = Planner(root, tools, github("d" * 40))
    assert planner.job_context(tools) == {"workflow_repository": "pirlruc/commondevops", "workflow_sha": sha}
    named = Planner(root, tools, github("d" * 40), {"o/source": root})
    assert named.job_context(root) == {"workflow_repository": "o/source", "workflow_sha": git(root, "rev-parse", "HEAD")}
    assert planner.job_context(root) == {"workflow_repository": "o/caller", "workflow_sha": "d" * 40}


def test_another_repository_on_this_machine_is_called(repos: tuple[Path, Path, str]) -> None:
    """The harness of a sibling repository tests its own workflows (CMN-HARNESS-002)."""
    root, tools, sha = repos
    text = (root / ".github/workflows/ci.yml").read_text().replace("pirlruc/commondevops", "o/source")
    (root / ".github/workflows/ci.yml").write_text(text)
    planner = Planner(root, root, github(sha), {"o/source": tools})
    assert [job.name for job in planner.jobs(root / ".github/workflows/ci.yml", root, {})] == ["ops / say"]
