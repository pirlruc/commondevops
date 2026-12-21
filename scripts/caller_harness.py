#!/usr/bin/env python3
"""Call every reusable workflow from a repository without its helper scripts.

``local`` renders the caller into a folder and runs it with the local runner.
``push`` sends it to an orphan ``feature-harness-<sha>`` branch of a second
repository, waits for the run, and deletes the branch. Each workflow in
``fixtures/harness/cases.yml`` has an input that must pass and one that must fail
(CI-035). The commit under test has to be on GitHub for ``push``.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "fixtures" / "harness" / "cases.yml"
WORKFLOWS = ROOT / ".github" / "workflows"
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


def _interface(name: str) -> tuple[set[str], dict[str, str]]:
    """Return the inputs of a reusable workflow and the permissions of its jobs."""
    workflow = yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text(encoding="utf-8"))
    inputs = set((workflow[True].get("workflow_call") or {}).get("inputs") or {})
    permissions: dict[str, str] = {}
    for job in workflow["jobs"].values():
        permissions |= job.get("permissions") or {}
    return inputs, permissions


def iac_image() -> str:
    """Return the ci-iac image that this repository pins, on Docker Hub.

    The GHCR package is private, so the second repository gets "manifest unknown"
    there. Docker Hub has the same digest and needs no login.
    """
    text = (WORKFLOWS / "devops-security.yml").read_text(encoding="utf-8")
    found = re.search(r"ghcr\.io/pirlruc/ci-iac:[\w.-]+@sha256:[0-9a-f]{64}", text)
    if not found:
        raise ValueError("devops-security.yml has no ci-iac pin")
    return found.group(0).replace("ghcr.io/", "docker.io/", 1)


def call(name: str, values: dict[str, Any], sha: str) -> dict[str, Any]:
    """Return the job that calls one workflow with one set of inputs."""
    inputs, permissions = _interface(name)
    given = dict(values)
    if given.get("image") == "ci-iac":
        given["image"] = iac_image()
    if "scripts_ref" in inputs:
        given["scripts_ref"] = sha
    uses = f"pirlruc/commondevops/.github/workflows/{name}.yml@{sha}"
    return {"permissions": permissions, "uses": uses, **({"with": given} if given else {})}


def caller_workflow(cases: dict[str, Any], sha: str) -> dict[str, Any]:
    """Return the workflow with one job per call and a verdict over all of them.

    Args:
        cases: The ``cases`` of the fixture file.
        sha: Commit under test.
    """
    jobs = {
        f"{name.removeprefix('common-')}-{expected}": call(name, case[expected], sha)
        for name, case in cases.items()
        for expected in ("pass", "fail")
        if expected in case
    }
    jobs["verdict"] = {
        "if": "always()",
        "needs": list(jobs),
        "runs-on": "ubuntu-24.04",
        "permissions": {},
        "steps": [{"name": "Compare", "env": {"NEEDS": "${{ toJSON(needs) }}"}, "run": VERDICT}],
    }
    return {"name": "Caller harness", "on": {"push": {"branches": ["feature-harness-*"]}}, "permissions": {}, "jobs": jobs}


def git(folder: Path, *args: str) -> str:
    """Run git in a folder and return its output."""
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def render(folder: Path, sha: str, repository: str) -> None:
    """Create the caller repository with two commits.

    Args:
        folder: Empty directory.
        sha: Commit under test.
        repository: ``owner/name`` that the branch belongs to.
    """
    data = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    workflow = yaml.safe_dump(caller_workflow(data["cases"], sha), sort_keys=False, width=1000)
    git(folder, "init", "-q", "-b", f"feature-harness-{sha[:12]}")
    git(folder, "remote", "add", "origin", f"https://github.com/{repository}.git")
    for files in ({**data["files"], ".github/workflows/caller-harness.yml": workflow}, data["changes"]):
        for name, text in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(folder, "add", "-A")
        git(folder, *IDENTITY, "commit", "-qm", "test: caller harness")
        git(folder, "update-ref", "refs/remotes/origin/main", "HEAD")


def run_local(folder: Path) -> int:
    """Run every call with the local runner and compare the results."""
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
    skip = [f"{name.removeprefix('common-')}-{kind}" for name, case in cases.items() for kind in case.get("github_only", [])]
    command = [sys.executable, str(ROOT / "scripts" / "run_ops_local.py"), ".github/workflows/caller-harness.yml"]
    options = ["--root", str(folder), "--skip", *skip]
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
    parser.add_argument("--repository", default="pirlruc/containerdevops", help="Second repository")
    parser.add_argument("--minutes", type=int, default=30)
    options = parser.parse_args(argv)
    sha = git(ROOT, "rev-parse", "HEAD")
    cache = Path.home() / ".cache" / "commondevops-local"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="harness-", dir=cache) as name:
        folder = Path(name)
        render(folder, sha, options.repository)
        if options.mode == "local":
            return run_local(folder)
        return run_remote(folder, options.repository, options.minutes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
