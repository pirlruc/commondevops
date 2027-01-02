#!/usr/bin/env python3
"""Call every reusable workflow of a repository from another one without its scripts.

``local`` renders the caller into a folder and runs it with the local runner.
``push`` sends it to an orphan ``feature-harness-<sha>`` branch of a second
repository, waits for the run, and deletes the branch. Each workflow with
``workflow_call`` has a case in ``fixtures/harness/cases.yml``: an input that must
pass and one that must fail, or the reason why not (CI-035). A workflow with modes
has ``modes``: one such pair per named mode. The commit under test
has to be on GitHub for ``push``.

A pair can name an ``actor``, such as ``dependabot[bot]``, and ``open_issues``:
one list of issue titles for ``pass`` and one for ``fail``, which a stand-in
``gh`` answers with. GitHub cannot fake either, so ``local`` runs such calls,
one runner per actor and list, and ``push`` leaves them out.

The default is this repository. Another one passes ``--source owner/name --root .``
and keeps its own case file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from ops_local_tree import copy_files

ROOT = Path(__file__).resolve().parents[1]
IAC_PAGE = ROOT / "docs" / "docker-hub-ci-iac.md"
PINS = ("scripts_ref", "devops_ref")
# Job permission levels from weakest to strongest (CMN-HARNESS-003).
LEVELS = ("none", "read", "write")
pause = time.sleep
IDENTITY = ("-c", "user.name=harness", "-c", "user.email=harness@localhost", "-c", "commit.gpgsign=false")
VERDICT = """python3 - <<'PY'
import json, os
needs = json.loads(os.environ["NEEDS"])
wrong = [f"{name} is {item['result']}" for name, item in needs.items()
         if item["result"] != ("success" if name.endswith("-pass") else "failure")]
print("\\n".join(wrong) or f"{len(needs)} calls ended as expected")
raise SystemExit(bool(wrong))
PY
"""
# The actor and the open issues of a call. None of either is a run of the pusher.
Group = tuple[str, "tuple[str, ...] | None"]
HERE: Group = ("", None)
GH = """#!/bin/sh
case "$1 $2" in
"auth token") ;;
"api repos/"*"/issues?state=all"*) cat "$(dirname "$0")/issues.json" ;;
*) echo "the gh of the harness has no answer for: $*" >&2; exit 1 ;;
esac
"""


@dataclass
class Source:
    """The repository under test."""

    repository: str = "pirlruc/commondevops"
    root: Path = ROOT

    def data(self) -> dict[str, Any]:
        """Return the case file."""
        path = self.root / "fixtures" / "harness" / "cases.yml"
        return dict(yaml.safe_load(path.read_text(encoding="utf-8")))

    def workflow(self, name: str) -> dict[Any, Any]:
        """Return one parsed workflow."""
        path = self.root / ".github" / "workflows" / f"{name}.yml"
        return dict(yaml.safe_load(path.read_text(encoding="utf-8")))

    def triggers(self, name: str) -> dict[str, Any]:
        """Return the ``on`` of a workflow. YAML reads a bare ``on`` key as True."""
        workflow = self.workflow(name)
        return dict(workflow.get("on", workflow.get(True)))

    def interface(self, name: str) -> tuple[set[str], dict[str, str]]:
        """Return the inputs of a reusable workflow and the permissions of its jobs."""
        workflow = self.workflow(name)
        inputs = set((self.triggers(name).get("workflow_call") or {}).get("inputs") or {})
        permissions: dict[str, str] = {}
        for job in workflow["jobs"].values():
            for scope, level in (job.get("permissions") or {}).items():
                permissions[scope] = max(level, permissions.get(scope, level), key=LEVELS.index)
        return inputs, permissions

    def reusable(self) -> set[str]:
        """Return the names of the workflows that another repository can call."""
        names = (path.stem for path in (self.root / ".github" / "workflows").glob("*.yml"))
        return {name for name in names if "workflow_call" in self.triggers(name)}

    def gaps(self) -> list[str]:
        """Return one line for each reusable workflow without its cases, and each case without a workflow."""
        cases = self.data()["cases"]
        reusable = self.reusable()
        lines = [f"{name} has no case" for name in sorted(reusable - set(cases))]
        lines += [f"{name} is not a reusable workflow" for name in sorted(set(cases) - reusable)]
        lines += [f"{name} has an empty modes mapping" for name, case in cases.items() if not pairs(case)]
        return lines + [f"{name} needs pass and fail, or why" for name in half_pairs(cases)]


def half_pairs(cases: dict[str, Any]) -> list[str]:
    """Return the name of each pair that lacks a pass or a fail call and gives no reason."""
    return [
        f"{name}{suffix}"
        for name, case in cases.items()
        for suffix, pair in pairs(case)
        if not {"pass", "fail"} <= set(pair) and not pair.get("why")
    ]


def pairs(case: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Return the pass and fail pairs of one case, each with its job-name suffix (CMN-HARNESSMODE-001).

    A case is one pair, or ``modes``: named pairs for a workflow whose modes run
    different steps. A named pair gets ``-<mode>`` in its job names.
    """
    modes = case.get("modes")
    if modes is None:
        return [("", case)]
    if not isinstance(modes, dict):
        return []
    return [(f"-{mode}", dict(pair or {})) for mode, pair in modes.items()]


def iac_image() -> str:
    """Return the newest ci-iac image, from the pull command of its Docker Hub page.

    The GHCR package is private, so the second repository gets "manifest unknown"
    there. Docker Hub has the same digest and needs no login.
    """
    found = re.search(r"docker pull (pirlruc/ci-iac@sha256:[0-9a-f]{64})", IAC_PAGE.read_text(encoding="utf-8"))
    if not found:
        raise ValueError(f"{IAC_PAGE.name} has no ci-iac digest")
    return f"docker.io/{found.group(1)}"


def call(source: Source, name: str, values: dict[str, Any], sha: str) -> dict[str, Any]:
    """Return the job that calls one workflow with one set of inputs."""
    inputs, permissions = source.interface(name)
    given = dict(values)
    if given.get("image") == "ci-iac":
        given["image"] = iac_image()
    given |= {pin: sha for pin in PINS if pin in inputs}
    uses = f"{source.repository}/.github/workflows/{name}.yml@{sha}"
    return {"permissions": permissions, "uses": uses, **({"with": given} if given else {})}


def group_of(pair: dict[str, Any], expected: str) -> Group:
    """Return the actor and the open issues of the ``expected`` call of a pair."""
    titles = (pair.get("open_issues") or {}).get(expected)
    return pair.get("actor", ""), None if titles is None else tuple(titles)


def calls(source: Source) -> Iterator[tuple[str, str, dict[str, Any], str]]:
    """Yield the job name, workflow, pair, and expected result of each call."""
    for name, case in source.data()["cases"].items():
        for suffix, pair in pairs(case):
            for expected in ("pass", "fail"):
                if expected in pair:
                    yield f"{name.removeprefix('common-')}{suffix}-{expected}", name, pair, expected


def groups(source: Source) -> list[Group]:
    """Return each actor and issue list of the calls, the pusher first."""
    return list(dict.fromkeys([HERE, *(group_of(pair, expected) for _, _, pair, expected in calls(source))]))


def caller_workflow(source: Source, sha: str, group: Group = HERE) -> dict[str, Any]:
    """Return the workflow with one job per call and a verdict over all of them.

    Args:
        source: Repository under test.
        sha: Commit under test.
        group: Actor and open issues whose calls the workflow holds.
    """
    jobs = {}
    for job, name, pair, expected in calls(source):
        if group_of(pair, expected) == group:
            jobs[job] = call(source, name, pair[expected], sha)
            if "needs" in pair and expected == "pass":
                jobs[job]["needs"] = pair["needs"]
    jobs["verdict"] = {
        "if": "always()",
        "needs": list(jobs),
        "runs-on": "ubuntu-24.04",
        "permissions": {},
        "steps": [{"name": "Compare", "env": {"NEEDS": "${{ toJSON(needs) }}"}, "run": VERDICT}],
    }
    # Its own text, because a group that a called workflow also uses cancels the call (CI-058).
    group = {"group": "caller-harness-${{ github.ref }}", "cancel-in-progress": True}
    on = {"push": {"branches": ["feature-harness-*"]}}
    return {"name": "Caller harness", "on": on, "permissions": {}, "concurrency": group, "jobs": jobs}


def git(folder: Path, *args: str) -> str:
    """Run git in a folder and return its output."""
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def render(source: Source, folder: Path, sha: str, repository: str) -> None:
    """Create the caller repository with two commits.

    ``copy`` in the case file maps a folder of the caller to a folder of the source.

    Args:
        source: Repository under test.
        folder: Empty directory.
        sha: Commit under test.
        repository: ``owner/name`` that the branch belongs to.
    """
    data = source.data()
    workflow = yaml.safe_dump(caller_workflow(source, sha), sort_keys=False, width=1000)
    git(folder, "init", "-q", "-b", f"feature-harness-{sha[:12]}")
    git(folder, "remote", "add", "origin", f"https://github.com/{repository}.git")
    for target, origin in (data.get("copy") or {}).items():
        copy_files(source.root / origin, folder / target, [])
    commits = ({**data["files"], ".github/workflows/caller-harness.yml": workflow}, data.get("changes") or {})
    for number, files in enumerate(commits):
        for name, text in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(folder, "add", "-A")
        git(folder, *IDENTITY, "commit", "-q", "--allow-empty", "-m", "test: caller harness")
        # Only the first commit is the base, so the changes show in a comparison with it.
        if number == 0:
            git(folder, "update-ref", "refs/remotes/origin/main", "HEAD")


def write_gh(folder: Path, titles: tuple[str, ...]) -> None:
    """Write a ``gh`` that answers the issue list with these titles, and nothing else."""
    issues = [{"number": number, "title": title, "state": "open"} for number, title in enumerate(titles, 1)]
    (folder / "issues.json").write_text(json.dumps(issues), encoding="utf-8")
    (folder / "gh").write_text(GH, encoding="utf-8")
    (folder / "gh").chmod(0o755)


def left_out(source: Source) -> list[str]:
    """Return the ``--skip`` names of the calls that only GitHub can run."""
    return [
        f"{name.removeprefix('common-')}{suffix}-{kind}"
        for name, case in source.data()["cases"].items()
        for suffix, pair in pairs(case)
        for kind in pair.get("github_only", [])
    ]


def run_group(source: Source, folder: Path, group: Group, scratch: Path) -> list[tuple[str, str]]:
    """Run the calls of one actor and issue list. Return each state and job name.

    Args:
        source: Repository under test.
        folder: Rendered caller.
        group: Actor and open issues.
        scratch: Empty folder for the caller workflow and the stand-in ``gh``.
    """
    actor, titles = group
    workflow = ".github/workflows/caller-harness.yml"
    if group != HERE:
        # Outside the caller, so no check of the caller reads it.
        workflow = str(scratch / "caller.yml")
        sha = git(source.root, "rev-parse", "HEAD")
        Path(workflow).write_text(yaml.safe_dump(caller_workflow(source, sha, group), width=1000), encoding="utf-8")
    env = None
    if titles is not None:
        write_gh(scratch, titles)
        env = {**os.environ, "PATH": f"{scratch}{os.pathsep}{os.environ['PATH']}"}
    command = [sys.executable, str(ROOT / "scripts" / "run_ops_local.py"), workflow]
    options = ["--root", str(folder), "--source", source.repository, str(source.root), "--skip", *left_out(source)]
    options += ["--actor", actor] if actor else []
    done = subprocess.run([*command, *options], capture_output=True, text=True, check=False, env=env)
    print(done.stdout + done.stderr)
    return re.findall(r"^(ok|FAILED): ([\w-]+) /", done.stdout, re.MULTILINE)


def call_results(lines: list[tuple[str, str]]) -> dict[str, bool]:
    """Return whether each call passed. The runner gives one state per job, and one failed job fails the call."""
    ended: dict[str, bool] = {}
    for state, name in lines:
        ended[name] = ended.get(name, True) and state == "ok"
    return ended


def run_local(source: Source, folder: Path) -> int:
    """Run every call with the local runner and compare the results."""
    results: list[tuple[str, str]] = []
    silent = 0
    for group in groups(source):
        with tempfile.TemporaryDirectory(prefix="harness-group-") as scratch:
            found = run_group(source, folder, group, Path(scratch))
        silent += not found
        results += found
    ended = call_results(results)
    wrong = [name for name, passed in ended.items() if passed is not name.endswith("-pass")]
    print(f"{len(ended)} calls ran, {len(wrong)} with another result than expected", *wrong, sep="\n  ")
    return int(bool(wrong) or bool(silent))


def run_remote(folder: Path, repository: str, minutes: int) -> int:
    """Push the branch, wait for the verdict job, and delete the branch.

    Args:
        folder: Rendered caller.
        repository: ``owner/name`` to push to.
        minutes: Time limit.

    Returns:
        0 when the verdict job passed.
    """
    branch = git(folder, "branch", "--show-current")
    sha = git(folder, "rev-parse", "HEAD")
    git(folder, "push", "-q", "origin", branch)
    query = f"repos/{repository}/commits/{sha}/check-runs?check_name=verdict"
    try:
        for _ in range(minutes * 3):
            raw = subprocess.run(["gh", "api", query], check=True, capture_output=True, text=True).stdout
            runs = json.loads(raw)["check_runs"]
            if runs and runs[0]["status"] == "completed":
                print(f"verdict: {runs[0]['conclusion']} {runs[0]['html_url']}")
                return int(runs[0]["conclusion"] != "success")
            pause(20)
    finally:
        git(folder, "push", "-q", "origin", "--delete", branch)
    print(f"error: no verdict after {minutes} minutes", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    """Render the caller and run it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["local", "push"])
    parser.add_argument("--source", default=Source.repository, help="Repository under test, owner/name")
    parser.add_argument("--root", type=Path, default=ROOT, help="Checkout of the repository under test")
    parser.add_argument("--repository", default="pirlruc/containerdevops", help="Second repository")
    parser.add_argument("--minutes", type=int, default=30)
    options = parser.parse_args(argv)
    source = Source(options.source, options.root.resolve())
    if gaps := source.gaps():
        print(*(f"error: {gap}" for gap in gaps), sep="\n", file=sys.stderr)
        return 1
    sha = git(source.root, "rev-parse", "HEAD")
    cache = Path.home() / ".cache" / "commondevops-local"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="harness-", dir=cache) as name:
        folder = Path(name)
        render(source, folder, sha, options.repository)
        if options.mode == "local":
            return run_local(source, folder)
        only_local = sum(group_of(pair, expected) != HERE for _, _, pair, expected in calls(source))
        print(f"left out: {only_local} calls with another actor or a stand-in gh run only locally")
        return run_remote(folder, options.repository, options.minutes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
