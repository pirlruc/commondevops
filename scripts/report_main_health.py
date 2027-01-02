#!/usr/bin/env python3
"""Keep one issue open while a workflow fails on the default branch (CMN-MAINHEALTH-001, CI-084).

``--results`` is ``toJSON(needs)`` of the caller. A failed job opens or updates
the issue of that workflow, a run without a failed or cancelled job closes it,
and a cancelled run changes nothing.
"""

from __future__ import annotations

import argparse
import json
import sys

from tracking_issues import Reminder, gh, sync


def outcomes(text: str) -> dict[str, str]:
    """Return the result of each job.

    Args:
        text: ``toJSON(needs)``.

    Raises:
        ValueError: The text names no job with a result.
    """
    parsed = json.loads(text)
    if not isinstance(parsed, dict) or not parsed or not all(isinstance(job, dict) for job in parsed.values()):
        raise ValueError("results must be toJSON(needs) with at least one job")
    return {name: str(job.get("result")) for name, job in parsed.items()}


def main(argv: list[str]) -> int:
    """Open, update, or close the issue of one workflow."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--run-url", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args(argv)
    try:
        results = outcomes(options.results)
    except ValueError as error:
        print(f"::error::{error}")
        return 1
    branch = str(gh(f"repos/{options.repository}")["default_branch"])
    if options.ref != f"refs/heads/{branch}":
        print(f"::notice::{options.ref} is not the default branch {branch}, so no issue changes")
        return 0
    failed = sorted(name for name, result in results.items() if result == "failure")
    if not failed and "cancelled" in results.values():
        print("::notice::the run was cancelled, so no issue changes")
        return 0
    marker = f"<!-- main-health:{options.workflow} -->"
    body = f"{marker}\nFailed jobs: {', '.join(failed)}.\n\nLatest failed run: {options.run_url}\n"
    wanted = [Reminder(f"{options.workflow} fails on {branch}", body, marker)] if failed else []
    why = f"A later run passed: {options.run_url}"
    sync(options.repository, wanted, marker, why, options.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
