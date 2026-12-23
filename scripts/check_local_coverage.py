#!/usr/bin/env python3
"""Fail when a local run leaves a CI job out without a word (CI-008).

A caller ends its local run with this script. Each job of the workflow has to be
in one of these lists, and is printed with ``ran`` or with its reason:

- the output of ``run-ops-local.sh`` (``--log``), which names the jobs that ran,
  the ones that only CI can run, and the ones whose condition is false;
- ``--ran JOB`` for a job that the local script runs on its own;
- ``--skipped "JOB: reason"`` for a job that it does not run.

A name that is not a job of the workflow fails too, so the lists cannot go stale.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

_RAN = re.compile(r"(?:ok|FAILED): (.+) \(\d+ s\)")
_NAMED = re.compile(r"  ([^:]+): (.+)")


def read_log(text: str) -> dict[str, str]:
    """Return the jobs that a run of ``run-ops-local.sh`` names.

    Args:
        text: Its output.

    Returns:
        ``ran``, or a reason, by the id of the job in the caller's workflow. A job
        that ran in part counts as run.
    """
    found: dict[str, str] = {}
    for line in text.splitlines():
        if ran := _RAN.fullmatch(line):
            found[ran.group(1).split(" / ")[0]] = "ran"
        elif named := _NAMED.fullmatch(line):
            found.setdefault(named.group(1).split(" / ")[0], named.group(2))
    return found


def report(name: str, jobs: list[str], given: dict[str, str], logged: dict[str, str]) -> list[str]:
    """Print one line for each covered job and return what is wrong.

    Args:
        name: File name of the workflow.
        jobs: Its job ids.
        given: Jobs of the command line, with ``ran`` or a reason.
        logged: Jobs of the logs, in the same form.
    """
    found = {**logged, **given}
    print(f"Jobs of {name}:", *(f"  {job}: {found[job]}" for job in jobs if found.get(job)), sep="\n")
    errors = [f"{job}: the local run neither ran nor named this job (CI-008)" for job in jobs if not found.get(job)]
    return errors + [f"{job}: is not a job of {name}" for job in given if job not in jobs]


def _given(options: argparse.Namespace) -> dict[str, str]:
    """Return the jobs that the command line names."""
    given = dict.fromkeys(options.ran, "ran")
    for item in options.skipped:
        name, _, reason = item.partition(":")
        given[name.strip()] = reason.strip()
    return given


def main(argv: list[str]) -> int:
    """Compare one workflow with the lists of one local run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path)
    parser.add_argument("--log", type=Path, action="append", default=[])
    parser.add_argument("--ran", action="append", default=[], metavar="JOB")
    parser.add_argument("--skipped", action="append", default=[], metavar="JOB: REASON")
    options = parser.parse_args(argv)
    jobs = list((yaml.safe_load(options.workflow.read_text(encoding="utf-8")) or {}).get("jobs") or {})
    if not jobs:
        print(f"error: {options.workflow} has no job (CI-035)", file=sys.stderr)
        return 1
    logged: dict[str, str] = {}
    for path in options.log:
        logged |= read_log(path.read_text(encoding="utf-8"))
    errors = report(options.workflow.name, jobs, _given(options), logged)
    print(*(f"error: {error}" for error in errors), sep="\n", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
