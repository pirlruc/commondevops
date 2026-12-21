#!/usr/bin/env python3
"""Compare code-scanning alerts of a pull request with its base (CI-069, CI-067).

Two findings fail:

- An analysis category has more open alerts on the pull request ref than on the
  base branch.
- An alert was dismissed after the pull request was opened, and its comment
  does not cite a valid deviation.

A rise is accepted when the pull request body cites ``deviation: <ID>`` and the
entry in docs/guardrail-deviations.yml is approved and in date. A pull request
ref with no analysis of the head commit fails, because then nothing was compared
(CI-035). GitHub processes an upload after the scan job ends, so the check waits
until two reads return the same categories.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from suppression_parse import lint_window_days, parse_deviations
from suppression_patterns import _DEVIATION_CITE
from suppression_rules import _review_problem

Alert = dict[str, Any]


def fetch(repo: str, path: str) -> list[Alert]:
    """Return every page of one code-scanning list.

    Args:
        repo: Repository as ``owner/name``.
        path: List path after ``code-scanning/`` with at least one query parameter.

    Returns:
        The items of all pages in one list.
    """
    raw = subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", f"repos/{repo}/code-scanning/{path}&per_page=100"],
        text=True,
    )
    return [item for page in json.loads(raw) for item in page]


def wait_for_analyses(repo: str, ref: str, sha: str, attempts: int, delay: float) -> set[str]:
    """Return the categories analysed for ``sha`` once two reads agree.

    Args:
        repo: Repository as ``owner/name``.
        ref: Ref that the scans uploaded to.
        sha: Commit that the scans analysed. Older uploads on the ref do not count.
        attempts: Largest number of reads.
        delay: Seconds between two reads.

    Returns:
        The settled categories, or an empty set when none arrived in time.
    """
    seen: set[str] = set()
    for attempt in range(attempts):
        if attempt:
            time.sleep(delay)
        analyses = fetch(repo, f"analyses?ref={ref}")
        found = {item["category"] for item in analyses if item["commit_sha"] == sha}
        if found and found == seen:
            return found
        seen = found
    return set()


def by_category(alerts: list[Alert]) -> dict[str, set[int]]:
    """Group open alert numbers by analysis category.

    Args:
        alerts: Alerts of one ref.

    Returns:
        Alert numbers per category, so that a fall in one scan does not hide a rise in another.
    """
    groups: dict[str, set[int]] = {}
    for alert in alerts:
        category = alert["most_recent_instance"].get("category", "")
        groups.setdefault(category, set()).add(alert["number"])
    return groups


def count_problems(head: list[Alert], base: list[Alert]) -> list[str]:
    """Return the categories whose open count rises.

    Args:
        head: Open alerts on the pull request ref.
        base: Open alerts on the base branch.

    Returns:
        One line per category, with the numbers of the new alerts.
    """
    before = by_category(base)
    problems: list[str] = []
    for category, numbers in sorted(by_category(head).items()):
        old = before.get(category, set())
        if len(numbers) > len(old):
            new = ", ".join(f"#{number}" for number in sorted(numbers - old))
            problems.append(f"{category}: {len(old)} open alerts on the base, {len(numbers)} here ({new})")
    return problems


def citation_problem(text: str, deviations: list[dict[str, str]], max_days: int) -> str | None:
    """Return why the text has no valid deviation, or None.

    Args:
        text: Dismissal comment or pull request body.
        deviations: Entries of docs/guardrail-deviations.yml.
        max_days: Furthest accepted review date, in days from today.

    Returns:
        A reason that fits after a subject, or None when the citation is valid.
    """
    cited = _DEVIATION_CITE.search(text)
    if cited is None:
        return "cites no deviation"
    entry = next((item for item in deviations if item["id"] == cited.group(1)), None)
    if entry is None:
        return f"{cited.group(1)} is not in docs/guardrail-deviations.yml"
    return _review_problem(entry, dt.datetime.now(dt.UTC).date(), max_days)


def dismissal_problems(
    alerts: list[Alert], since: str, deviations: list[dict[str, str]], max_days: int
) -> list[str]:
    """Return the alerts dismissed after ``since`` without a valid deviation.

    Args:
        alerts: Dismissed alerts of the repository.
        since: ISO 8601 time. An earlier dismissal belongs to another pull request.
        deviations: Entries of docs/guardrail-deviations.yml.
        max_days: Furthest accepted review date, in days from today.

    Returns:
        One line per alert.
    """
    problems: list[str] = []
    for alert in alerts:
        if (alert.get("dismissed_at") or "") < since:
            continue
        reason = citation_problem(alert.get("dismissed_comment") or "", deviations, max_days)
        if reason:
            problems.append(f"alert #{alert['number']} was dismissed: {reason}")
    return problems


def _parser() -> argparse.ArgumentParser:
    """Return the CLI parser. The pull request body comes from PR_BODY."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--head-ref", required=True, help="refs/pull/<n>/merge")
    parser.add_argument("--head-sha", required=True, help="Commit that the scans analysed")
    parser.add_argument("--base-ref", required=True, help="refs/heads/<branch>")
    parser.add_argument("--since", required=True, help="Creation time of the pull request")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--attempts", type=int, default=20)
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between reads")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Compare the alerts and print every problem."""
    args = _parser().parse_args(argv)
    if not wait_for_analyses(args.repo, args.head_ref, args.head_sha, args.attempts, args.delay):
        print(f"error: {args.head_sha} has no settled analysis, so nothing was compared", file=sys.stderr)
        return 1
    path = args.root / "docs" / "guardrail-deviations.yml"
    deviations = parse_deviations(path.read_text(encoding="utf-8")) if path.is_file() else []
    max_days = lint_window_days(args.root)
    rises = count_problems(
        fetch(args.repo, f"alerts?state=open&ref={args.head_ref}"),
        fetch(args.repo, f"alerts?state=open&ref={args.base_ref}"),
    )
    if rises and citation_problem(os.environ.get("PR_BODY", ""), deviations, max_days) is None:
        print("accepted by the deviation in the pull request body:\n" + "\n".join(rises))
        rises = []
    dismissed = fetch(args.repo, "alerts?state=dismissed&sort=updated")
    problems = rises + dismissal_problems(dismissed, args.since, deviations, max_days)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("code-scanning alerts did not rise")
    return 0


if __name__ == "__main__":
    sys.exit(main())
