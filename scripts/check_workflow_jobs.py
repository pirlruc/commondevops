#!/usr/bin/env python3
"""Check the jobs of every workflow: skipped needs (CI-071), ref inputs (CI-034),
result names that parallel calls share (CI-058), and the needs of the job that
stands for all others in the required checks (CI-044), whatever its name.

A checkout of a caller's ``ref`` input falls back to ``github.sha`` when the
input is empty. A job with a write scope, and a job that runs scripts of another
repository, also reject a branch name: an earlier step resolves the input under
``refs/tags/`` or matches a 40-character SHA.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml
from workflow_result_names import result_name_errors
from workflow_skip_needs import _needs, skip_needs_errors

_INPUT = re.compile(r"\binputs\.([A-Za-z0-9_-]+)")
_SCHEDULED = re.compile(r"(\$\{\{\s*)?github\.event_name == 'schedule'(\s*\}\})?")
_IMMUTABLE = re.compile(r"refs?/tags/|\[0-9a-f\]\{40\}|\[!0-9a-f\]")
_OWN = re.compile(r"\$\{\{\s*github\.repository\s*\}\}")


def _writes(job: dict[str, Any], default: object) -> bool:
    """Return True when the job token has a write scope.

    Args:
        job: One parsed job.
        default: Top-level ``permissions`` of the workflow.

    Returns:
        True for a write scope, ``write-all``, or no declaration at all.
    """
    permissions = job.get("permissions", default)
    if isinstance(permissions, dict):
        return "write" in permissions.values()
    return permissions != "read-all"


def _checks_input(step: dict[str, Any], name: str) -> bool:
    """Return True when a step tests that an input is a tag or a full SHA.

    Args:
        step: One parsed step.
        name: Input name.

    Returns:
        True when the script resolves a tag or matches a full SHA and reads the input.
    """
    environment = " ".join(str(value) for value in (step.get("env") or {}).values())
    return bool(_IMMUTABLE.search(str(step.get("run", "")))) and f"inputs.{name}" in environment


def _rejects_branch(steps: list[dict[str, Any]], name: str) -> bool:
    """Return whether one of the steps tests that an input is a tag or a full SHA."""
    return any(_checks_input(step, name) for step in steps)


def _ref_input(step: dict[str, Any]) -> tuple[str, str, bool] | None:
    """Return what a checkout takes from an input.

    Args:
        step: One parsed step.

    Returns:
        The input name, the ref expression, and whether the checkout reads another
        repository. None for any other step, and for a checkout with a fixed ref.
    """
    if not str(step.get("uses", "")).startswith("actions/checkout@"):
        return None
    given = step.get("with") or {}
    ref = str(given.get("ref", ""))
    found = _INPUT.search(ref)
    other = bool(given.get("repository")) and not _OWN.fullmatch(str(given["repository"]).strip())
    return (found.group(1), ref, other) if found else None


def _ref_problems(
    steps: list[dict[str, Any]], index: int, taken: tuple[str, str, bool], optional: bool, writes: bool
) -> list[str]:
    """Return the problems of one checkout that takes an input.

    A check of the caller's own ref can come after the checkout, because it needs
    the tags. For another repository it comes before.

    Args:
        steps: The steps of the job.
        index: Position of the checkout.
        taken: Result of ``_ref_input``.
        optional: Whether the caller can leave the input out.
        writes: Whether the job token has a write scope.
    """
    key, ref, other = taken
    problems: list[str] = []
    if optional and "github.sha" not in ref:
        problems.append(f"an empty {key} does not fall back to github.sha (CI-034)")
    if other and not _rejects_branch(steps[:index], key):
        problems.append(f"checks out another repository and does not reject a branch in {key} before that (CI-034)")
    elif writes and not _rejects_branch(steps, key):
        problems.append(f"has a write scope and does not reject a branch in {key} (CI-034)")
    return problems


def _job_ref_errors(job: dict[str, Any], default: object, declared: dict[str, Any]) -> list[str]:
    """Return the CI-034 problems of one job."""
    steps = job.get("steps") or []
    problems: list[str] = []
    for index, step in enumerate(steps):
        if taken := _ref_input(step):
            optional = not (declared.get(taken[0]) or {}).get("required")
            problems.extend(_ref_problems(steps, index, taken, optional, _writes(job, default)))
    return problems


def ref_input_errors(workflow: dict[str, Any]) -> list[str]:
    """Return the CI-034 problems of one parsed workflow.

    Args:
        workflow: One parsed workflow file.

    Returns:
        One line per problem, starting with the job name.
    """
    call = _triggers(workflow).get("workflow_call") or {}
    declared = call.get("inputs") or {}
    default = workflow.get("permissions")
    return [
        f"{name}: {problem}"
        for name, job in workflow.get("jobs", {}).items()
        for problem in _job_ref_errors(job, default, declared)
    ]


def _stands_for_all(name: str, job: dict[str, Any]) -> bool:
    """Return whether a job is the one that the required checks wait for.

    It calls ``common-required-jobs`` with the results of jobs it needs. A call
    with fixed results only tests the shared workflow.
    """
    if "/common-required-jobs.yml" not in str(job.get("uses", "")):
        return False
    return name == "required" or bool(_needs(job)) or "needs" in str((job.get("with") or {}).get("results", ""))


def required_job_errors(jobs: dict[str, Any]) -> list[str]:
    """Return the jobs that the aggregate job does not need, under any name.

    The list has to be direct. When a needed job depends on a failed one, it is
    skipped, and ``common-required-jobs`` accepts that. A job that only a schedule
    starts never runs on a pull request, so it can be left out. A workflow has one
    aggregate.

    Args:
        jobs: The ``jobs`` of one workflow.
    """
    found = sorted(name for name, job in jobs.items() if _stands_for_all(name, job))
    return _missing_needs(jobs, found[0]) if len(found) == 1 else _several(found)


def _several(found: list[str]) -> list[str]:
    """Return the problem of a workflow with more than one aggregate."""
    if len(found) > 1:
        return [f"{', '.join(found)}: more than one job stands for all others (CI-044)"]
    return []


def _missing_needs(jobs: dict[str, Any], name: str) -> list[str]:
    """Return the problem of an aggregate that leaves a job out."""
    listed = {name, *_needs(jobs[name])}
    missing = [other for other, job in jobs.items() if other not in listed and not _only_scheduled(job)]
    text = "{}: does not need {}, so a failure there does not count (CI-044)"
    return [text.format(name, ", ".join(sorted(missing)))] if missing else []


def _only_scheduled(job: dict[str, Any]) -> bool:
    """Return whether the condition of a job is the schedule event and nothing else."""
    return bool(_SCHEDULED.fullmatch(str(job.get("if", "")).strip()))


def _triggers(workflow: dict[Any, Any]) -> dict[str, Any]:
    """Return the ``on`` mapping. YAML 1.1 reads the bare key as True."""
    triggers = workflow.get("on", workflow.get(True))
    return triggers if isinstance(triggers, dict) else {}


def main(argv: list[str]) -> int:
    """Check every workflow in a directory."""
    root = Path(argv[1] if len(argv) > 1 else ".github/workflows")
    files = sorted([*root.glob("*.yml"), *root.glob("*.yaml")])
    if not files:
        print(f"error: no workflow in {root}", file=sys.stderr)
        return 1
    found: list[str] = []
    for path in files:
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        errors = [
            *skip_needs_errors(workflow.get("jobs", {})),
            *required_job_errors(workflow.get("jobs", {})),
            *ref_input_errors(workflow),
            *result_name_errors(workflow),
        ]
        found.extend(f"{path.name}: {item}" for item in errors)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print(f"workflow jobs ok ({len(files)} workflows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
