#!/usr/bin/env python3
"""CI-058. A reusable workflow group names the caller workflow and the ref.

CI-002. A caller workflow has a group, for the run or for each job.

The call-side format is the last format() in the group. A dispatch-only
format that mentions github.workflow does not satisfy the call path. A workflow
that a caller can use for several targets also names an input in that format.

A called workflow sees the event of its caller. A dispatch branch therefore
compares github.workflow with the workflow's own name. Without that, parallel
calls from a dispatched caller share one group and cancel each other.

github.workflow is the caller. Two reusable workflows whose groups start with the
same text therefore cancel each other in one caller, so each has its own text.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml
from concurrency_texts import FORMAT_RE, GROUP_RE, shared_groups

NAME_RE = re.compile(r"(?m)^name:\s*(.+?)\s*$")
DISPATCH = "github.event_name == 'workflow_dispatch'"
CALL_INPUTS_RE = re.compile(r"(?m)^  workflow_call:\n((?:    .*\n|\n)+)")
# Inputs that name what one call works on. scripts_ref, blocking, and the like
# have the same value in every call of one caller.
TARGET_RE = re.compile(
    r"(?m)^      (working_directory|dockerfile|image|image_name|images|artifact_name"
    r"|release_artifact|results|results_artifact|spec|specs_dir|target|package"
    r"|languages|sarif_category|vendored_dir|concurrency_suffix):"
)


def call_side(group: str) -> str:
    """Return the format() that runs when the workflow is called."""
    matches = list(FORMAT_RE.finditer(group))
    if not matches:
        return group
    return matches[-1].group(0)


def _caller_groups(workflow: dict[Any, Any]) -> tuple[list[str], list[object]]:
    """Return the jobs that no group covers, and every group of the workflow."""
    jobs = workflow.get("jobs") or {}
    own = {job: body["concurrency"] for job, body in jobs.items() if isinstance(body, dict) and "concurrency" in body}
    if "concurrency" in workflow:
        return [], [workflow["concurrency"], *own.values()]
    return [str(job) for job in jobs if job not in own], list(own.values())


def caller_problems(text: str, name: str) -> list[str]:
    """Return CI-002 problems for a workflow that no other one calls.

    It needs a group for the run, or one for each job.
    """
    try:
        workflow = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return [f"{name}: not YAML: {' '.join(str(error).split())}"]
    bare, groups = _caller_groups(workflow if isinstance(workflow, dict) else {})
    if bare or not groups:
        named = f" for: {', '.join(bare)}" if bare else ""
        return [f"{name}: caller workflow has no concurrency group{named}"]
    if any("run_id" in str(group) for group in groups):
        return [f"{name}: concurrency group uses github.run_id"]
    return []


def problems(text: str, name: str) -> list[str]:
    """Return CI-058 and CI-002 problems for one workflow file."""
    if "workflow_call:" not in text:
        return caller_problems(text, name)
    found = GROUP_RE.search(text)
    if found is None:
        return [f"{name}: reusable workflow has no concurrency group"]
    group = found.group(0)
    if "run_id" in group:
        return [f"{name}: concurrency group uses github.run_id"]
    found_problems = dispatch_problems(text, group, name)
    missing = missing_terms(text, call_side(group))
    if missing:
        found_problems.append(f"{name}: call-side group is missing {', '.join(missing)}")
    return found_problems


def missing_terms(text: str, side: str) -> list[str]:
    """Return the terms that the call-side format lacks."""
    missing = [term for term in ("github.workflow", "github.ref") if term not in side]
    declared = CALL_INPUTS_RE.search(text)
    targets = TARGET_RE.findall(declared.group(1)) if declared else []
    if targets and "inputs." not in side:
        missing.append(f"an inputs term for the target ({', '.join(targets)})")
    return missing + (missing_lists(declared.group(1), side) if declared else [])


def missing_lists(inputs: str, side: str) -> list[str]:
    """Return each list input that replaces an input of the group and is not in it.

    ``dockerfiles`` replaces ``dockerfile``, which then has its default in every call.
    """
    named = set(re.findall(r"inputs\.(\w+)", side))
    if "concurrency_suffix" in named:
        return []
    lists = re.findall(r"(?m)^      (\w+)s:", inputs)
    return [f"inputs.{name}s" for name in lists if name in named and f"{name}s" not in named]


def dispatch_problems(text: str, group: str, name: str) -> list[str]:
    """Return a problem when the dispatch branch also matches a called run."""
    title = NAME_RE.search(text)
    own = f"github.workflow == '{title.group(1).strip(chr(34))}'" if title else ""
    if DISPATCH not in group or (own and own in group):
        return []
    return [f"{name}: the dispatch branch does not compare github.workflow with the workflow name"]


def main(argv: list[str]) -> int:
    """Check every workflow under the given directory."""
    root = Path(argv[1] if len(argv) > 1 else ".github/workflows")
    paths = sorted([*root.glob("*.yml"), *root.glob("*.yaml")])
    found: list[str] = [] if paths else [f"{root}: no workflow file, so nothing was checked (CI-035)"]
    texts = {path.name: path.read_text(encoding="utf-8") for path in paths}
    for name, text in texts.items():
        found.extend(problems(text, name))
    found.extend(shared_groups(texts))
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print(f"concurrency groups ok ({root})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
