#!/usr/bin/env python3
"""Call every reusable workflow of a repository from another one without its scripts.

``local`` renders the caller into a folder and runs it with the local runner.
``push`` sends it to an orphan ``feature-harness-<sha>`` branch of a second
repository, waits for the run, and deletes the branch. Each workflow with
``workflow_call`` has a case in ``fixtures/harness/cases.yml``: an input that must
pass and one that must fail, or the reason why not (CI-035). A workflow with modes
has ``modes``: one such pair per named mode. The commit under test
has to be on GitHub for ``push``.

The default is this repository. Another one passes ``--source owner/name --root .``
and keeps its own case file.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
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


def caller_workflow(source: Source, sha: str) -> dict[str, Any]:
    """Return the workflow with one job per call and a verdict over all of them.

    Args:
        source: Repository under test.
        sha: Commit under test.
    """
    jobs = {
        f"{name.removeprefix('common-')}{suffix}-{expected}": call(source, name, pair[expected], sha)
        for name, case in source.data()["cases"].items()
        for suffix, pair in pairs(case)
        for expected in ("pass", "fail")
        if expected in pair
    }
    for name, case in source.data()["cases"].items():
        for suffix, pair in pairs(case):
            if "needs" in pair:
                jobs[f"{name.removeprefix('common-')}{suffix}-pass"]["needs"] = pair["needs"]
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


def run_local(source: Source, folder: Path) -> int:
    """Run every call with the local runner and compare the results."""
    cases = source.data()["cases"]
    skip = [
        f"{name.removeprefix('common-')}{suffix}-{kind}"
        for name, case in cases.items()
        for suffix, pair in pairs(case)
        for kind in pair.get("github_only", [])
    ]
    command = [sys.executable, str(ROOT / "scripts" / "run_ops_local.py"), ".github/workflows/caller-harness.yml"]
    options = ["--root", str(folder), "--source", source.repository, str(source.root), "--skip", *skip]
    done = subprocess.run([*command, *options], capture_output=True, text=True, check=False)
    print(done.stdout + done.stderr)
    results = re.findall(r"^(ok|FAILED): ([\w-]+) /", done.stdout, re.MULTILINE)
    wrong = [name for state, name in results if (state == "ok") is not name.endswith("-pass")]
    print(f"{len(results)} calls ran, {len(wrong)} with another result than expected", *wrong, sep="\n  ")
    return int(bool(wrong) or not results)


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
        return run_remote(folder, options.repository, options.minutes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
