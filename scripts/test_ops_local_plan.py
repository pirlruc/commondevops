"""The local runner finds the jobs of a caller workflow and names the rest.

A job that cannot run on this machine is a gap in the local result. The list of
gaps has to be complete, or a green local run says more than it proved.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from local_repos import github
from local_workflows import caller_file, create
from ops_local_job import Job, Result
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
    ]
    assert planner.off == ["ops / quiet"]
    assert [item.label for item in planner.waiting] == ["after"]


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


@pytest.mark.parametrize(("token", "stands_in"), [("gh-token", "gh-token"), ("", "local-run-has-no-token")])
def test_a_passed_secret_counts_as_set(repos: tuple[Path, Path, str], token: str, stands_in: str) -> None:
    """The repository has the secret in CI; a secret that no call passes stays empty."""
    root, tools, sha = repos
    (root / ".github/workflows/ci.yml").write_text(
        "jobs: {a: {uses: ./.github/workflows/mid.yml, secrets: {token: '${{ secrets.REPO_SECRET }}'}}}"
    )
    (root / ".github/workflows/mid.yml").write_text(
        "on: {workflow_call: }\njobs:\n  b:\n    uses: ./.github/workflows/leaf.yml\n"
        "    secrets: {inner: '${{ secrets.token }}', other: '${{ secrets.absent }}'}\n"
    )
    (root / ".github/workflows/leaf.yml").write_text(
        "on: {workflow_call: }\njobs: {c: {runs-on: ubuntu-24.04, steps: []}}\n"
    )
    planner = Planner(root, tools, {**github(sha), "token": token})
    [job] = planner.jobs(root / ".github/workflows/ci.yml", root, {})
    assert job.contexts["secrets"] == {"inner": stands_in, "other": ""}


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


SMOKE = """
on:
  workflow_call:
    inputs: {word: {type: string, default: none}}
jobs:
  check: {runs-on: ubuntu-24.04, steps: [{run: 'test "${{ inputs.word }}" = hello'}]}
"""
CALLS = """
on: push
jobs:
  changes: {runs-on: ubuntu-24.04, outputs: {word: '${{ steps.x.outputs.word }}'}, steps: [{run: 'true'}]}
  mac: {runs-on: macos-15, steps: []}
  never: {if: 'false', runs-on: ubuntu-24.04, steps: []}
"""


def released(repos: tuple[Path, Path, str], call: str, *results: Result, left_out: list[str] | None = None) -> tuple[list[Job], Planner]:
    """Plan a caller with one waiting call named ``smoke`` and hand it the results."""
    root, tools, sha = repos
    (root / ".github/workflows/smoke.yml").write_text(SMOKE)
    (root / ".github/workflows/ci.yml").write_text(f"{CALLS}  smoke: {{uses: ./.github/workflows/smoke.yml, {call}}}\n")
    planner = Planner(root, tools, github(sha))
    assert [job.name for job in planner.jobs(root / ".github/workflows/ci.yml", root, {})] == ["changes"]
    return planner.release(list(results), left_out or []), planner


CHANGED = Result("changes", outputs={"word": "hello"})


@pytest.mark.parametrize(
    "call",
    [
        "needs: changes",
        "needs: [changes], if: needs.changes.outputs.word == 'hello', with: {word: '${{ needs.changes.outputs.word }}'}",
        "needs: [changes, never], if: always()",
    ],
)
def test_a_call_runs_after_the_jobs_that_it_needs(repos: tuple[Path, Path, str], call: str) -> None:
    """A fixture call behind a change filter runs before the push (CMN-LOCALNEEDS-001)."""
    jobs, planner = released(repos, call, CHANGED)
    assert [job.name for job in jobs] == ["smoke / check"]
    assert jobs[0].contexts["inputs"]["word"] == ("hello" if "with" in call else "none")
    assert not planner.waiting


@pytest.mark.parametrize(
    ("call", "reason"),
    [
        ("needs: mac", "needs mac, which did not run here in full"),
        ("needs: typo", "needs typo, which did not run here in full"),
        ("needs: changes, if: needs.changes.outputs.other == 'x'", "reads the output other of changes, which is not known here"),
        ("needs: changes, if: 'nope()'", "nope"),
        ("needs: smoke", "needs smoke, which did not run here in full"),
    ],
)
def test_a_call_with_an_unknown_need_is_named(repos: tuple[Path, Path, str], call: str, reason: str) -> None:
    """It is a gap of the local run, with its reason."""
    jobs, planner = released(repos, call, CHANGED)
    assert not jobs
    assert not planner.waiting
    assert reason in planner.not_run[-1]


@pytest.mark.parametrize(
    ("call", "result"),
    [
        ("needs: changes", Result("changes", failed=True)),
        ("needs: [changes, never]", CHANGED),
        ("needs: changes, if: needs.changes.outputs.word == 'x'", CHANGED),
    ],
)
def test_a_call_that_ci_skips_is_off(repos: tuple[Path, Path, str], call: str, result: Result) -> None:
    """A failed or skipped need and a false condition stop the call on GitHub too."""
    jobs, planner = released(repos, call, result)
    assert not jobs
    assert planner.off[-1] == "smoke"


def test_a_need_left_out_on_the_command_line_blocks_the_call(repos: tuple[Path, Path, str]) -> None:
    """The needed job has no result."""
    planner = released(repos, "needs: changes", left_out=["changes: left out on the command line"])[1]
    assert planner.not_run[-1] == "smoke: needs changes, which did not run here in full"


def test_a_call_waits_for_another_waiting_call(repos: tuple[Path, Path, str]) -> None:
    """The second one starts one round later."""
    more = "needs: changes}\n  last: {uses: ./.github/workflows/smoke.yml, needs: smoke"
    jobs, planner = released(repos, more, CHANGED)
    assert [job.name for job in jobs] == ["smoke / check"]
    assert [job.name for job in planner.release([CHANGED, Result("smoke / check")], [])] == ["last / check"]
