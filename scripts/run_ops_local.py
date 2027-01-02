#!/usr/bin/env python3
"""Run the jobs of a caller workflow on this machine (CI-008).

The steps come from the reusable workflows of this checkout, with the inputs of
the caller, so nothing is reimplemented. ``run-ops-local.sh`` fetches the commit
that the caller pins and starts this file from it. A job that cannot run here is
named at the end.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from ops_local_checkout import Places
from ops_local_job import Job, JobRun, Result
from ops_local_plan import Planner
from ops_local_tree import git

HERE = Path(__file__).resolve().parents[1]
PYTHON = "3.13"
CACHE = Path.home() / ".cache" / "commondevops-local"
_VERSIONS = (
    ["docker", "version", "--format", "Docker {{.Server.Version}}"],
    ["docker", "buildx", "version"],
    ["docker", "compose", "version"],
)


def github_context(root: Path, actor: str = "local") -> dict[str, Any]:
    """Return a pull-request event from the current branch to the default branch.

    Args:
        root: Working tree of the caller.
        actor: Who runs the workflow and opened the pull request.
    """
    remote = git(root, "remote", "get-url", "origin").removesuffix(".git")
    token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=False).stdout.strip()
    pull_request = {"base": {"sha": git(root, "merge-base", "HEAD", "origin/main")}, "user": {"login": actor}}
    repository = {"default_branch": "main", "private": False, "fork": False}
    return {
        "event_name": "pull_request",
        "event": {"pull_request": pull_request, "repository": repository},
        "repository": "/".join(re.split(r"[/:]", remote)[-2:]),
        "ref": "refs/pull/0/merge",
        "base_ref": "main",
        "sha": git(root, "rev-parse", "HEAD"),
        "actor": actor,
        "workflow": "local",
        "token": token,
    }


def print_versions() -> None:
    """Print the container tools, because a build can differ between versions."""
    for command in _VERSIONS:
        try:
            done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=20)
        except OSError:
            print("docker is not on PATH")
            return
        print(done.stdout.strip() or f"{' '.join(command[:2])}: no answer")


def python_folder(root: Path) -> Path:
    """Return the folder of a Python 3.13 that has pip, as on the runner.

    Args:
        root: Any folder. uv downloads the interpreter to its own cache.
    """
    command = ["uv", "python", "find", "--no-project", "--system", "--managed-python", PYTHON]
    if subprocess.run(command, cwd=root, capture_output=True, check=False).returncode:
        subprocess.run(["uv", "python", "install", PYTHON], cwd=root, check=True)
    found = subprocess.run(command, cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    return Path(found).parent


def execute(jobs: list[Job], places: Places, workers: int) -> list[Result]:
    """Run the jobs in parallel, each in its own workspace.

    Args:
        jobs: Jobs to run.
        places: Folders. Each job gets a workspace and a home below them.
        workers: Number of jobs at the same time.

    Returns:
        One result per job.
    """

    def one(job: Job) -> Result:
        slug = re.sub(r"[^a-z0-9]+", "-", job.name.lower())
        own = Places(places.root, places.tools, places.work / slug, places.home / slug, places.python, places.sources)
        started = time.monotonic()
        result = JobRun(job, own).run()
        print(f"{'FAILED' if result.failed else 'ok'}: {job.name} ({time.monotonic() - started:.0f} s)", flush=True)
        return result

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, jobs))


def _arguments(argv: list[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path, help="Workflow file of the caller")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", nargs=2, action="append", default=[], metavar=("NAME", "FOLDER"),
                        help="Another repository with reusable workflows, and its folder on this machine")
    parser.add_argument("--actor", default="local", help="github.actor and author of the pull request")
    parser.add_argument("--only", nargs="*", default=[], help="Parts of job names to run")
    parser.add_argument("--skip", nargs="*", default=[], help="Parts of job names to leave out")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--verbose", action="store_true", help="Print the log of every job")
    return parser.parse_args(argv)


def select(jobs: list[Job], only: list[str], skip: list[str]) -> tuple[list[Job], list[str]]:
    """Split the jobs by the ``--only`` and ``--skip`` options.

    Args:
        jobs: Every job that can run here.
        only: Parts of names to keep. Empty keeps all.
        skip: Parts of names to leave out.

    Returns:
        The jobs to run, and one line for each job left out.
    """

    def wanted(name: str) -> bool:
        kept = not only or any(part in name for part in only)
        return kept and not any(part in name for part in skip)

    left_out = [f"{job.name}: left out on the command line" for job in jobs if not wanted(job.name)]
    return [job for job in jobs if wanted(job.name)], left_out


def print_gaps(results: list[Result], not_run: list[str], off: list[str]) -> None:
    """Print every part that did not run, and the jobs that CI does not run either."""
    skipped = [f"{result.name}: {step}" for result in results for step in result.skipped]
    print("\nNot run here. CI runs these:", *sorted([*not_run, *skipped]), sep="\n  ")
    if off:
        print("\nOff for a pull request:", *(f"{name}: its condition is false" for name in sorted(off)), sep="\n  ")


def report(results: list[Result], not_run: list[str], off: list[str], verbose: bool) -> list[str]:
    """Print the logs of failed jobs and every part that did not run.

    Args:
        results: Results of the jobs that ran.
        not_run: One line for each job that did not.
        off: Jobs whose condition is false. CI does not run them either.
        verbose: Print every log.

    Returns:
        The names of the failed jobs.
    """
    failed = [result.name for result in results if result.failed]
    for result in filter(lambda item: verbose or item.failed, results):
        print(f"\n===== {result.name}\n{result.log}")
    print_gaps(results, not_run, off)
    print(f"\n{len(results)} jobs ran, {len(failed)} failed", *failed, sep="\n  ")
    return failed


def main(argv: list[str]) -> int:
    """Run the workflow."""
    options = _arguments(argv)
    root = options.root.resolve()
    print_versions()
    sources = {name: Path(folder).resolve() for name, folder in options.source}
    planner = Planner(root, HERE, github_context(root, options.actor), sources)
    jobs, left_out = select(list(planner.jobs(root / options.workflow, root, {})), options.only, options.skip)
    CACHE.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run-", dir=CACHE))
    try:
        places = Places(root, HERE, work, CACHE / "home", python_folder(root), sources)
        results = execute(jobs, places, options.workers)
        while planner.waiting:
            jobs, more = select(planner.release(results, left_out), options.only, options.skip)
            left_out += more
            results += execute(jobs, places, options.workers)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    failed = report(results, [*planner.not_run, *left_out], planner.off, options.verbose)
    # A run without a job checked nothing, so it is not a pass (CI-035).
    return 0 if results and not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
