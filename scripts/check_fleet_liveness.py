#!/usr/bin/env python3
"""Report a repository that starts no runs, from another repository (CI-072).

The schedule liveness check runs inside the repository it checks, so it cannot
see a repository whose events stopped starting runs. This check reads a list of
repositories from outside them. For each one it fails when the window has commits
on the default branch but no workflow run, or a merged pull request whose head
commit has no check suite (CMN-FLEETLIVE-001). Any API error fails the check
(CI-035): an outage that cannot be read is not a pass.

Usage:
    check_fleet_liveness.py --days 7 owner/one owner/two

The token in GH_TOKEN reads the commits, pull requests, Actions runs and check
suites of every listed repository.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

API = "https://api.github.com"
Fetch = Callable[[str], Any]
REPO_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")


class ApiError(RuntimeError):
    """The API could not answer one request."""


def http_fetch(token: str) -> Fetch:
    """Return a function that reads one API path as JSON with the token.

    Args:
        token: GitHub token that can read every listed repository.
    """

    def fetch(path: str) -> Any:
        request = urllib.request.Request(  # noqa: S310
            f"{API}/{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ApiError(f"{path}: {exc}") from exc

    return fetch


def valid_name(name: str) -> bool:
    """Return whether a name has the form owner/repository.

    Args:
        name: The repository name to check.
    """
    parts = name.split("/")
    return len(parts) == 2 and all(part and set(part) <= REPO_CHARS for part in parts)


def merged_heads(fetch: Fetch, repo: str, since: datetime) -> list[tuple[int, str]]:
    """Return number and head commit of each pull request merged since a time.

    Args:
        fetch: Reads one API path.
        repo: owner/repository.
        since: Start of the window.
    """
    pulls = fetch(f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=50")
    merged = []
    for pull in pulls:
        stamp = pull.get("merged_at")
        if stamp and datetime.fromisoformat(stamp) >= since:
            merged.append((int(pull["number"]), str(pull["head"]["sha"])))
    return merged


def judge(fetch: Fetch, repo: str, since: datetime) -> list[str]:
    """Return what is wrong with one repository in the window.

    Args:
        fetch: Reads one API path.
        repo: owner/repository.
        since: Start of the window.
    """
    stamp = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    problems = []
    commits = fetch(f"repos/{repo}/commits?since={stamp}&per_page=1")
    runs = fetch(f"repos/{repo}/actions/runs?created=%3E%3D{stamp}&per_page=1")
    if commits and int(runs.get("total_count", 0)) == 0:
        problems.append(f"{repo} has commits since {stamp} but no workflow run")
    for number, sha in merged_heads(fetch, repo, since):
        suites = fetch(f"repos/{repo}/commits/{sha}/check-suites?per_page=1")
        if int(suites.get("total_count", 0)) == 0:
            problems.append(f"{repo} merged pull request #{number}, whose head {sha[:12]} has no check suite")
    return problems


def check(fetch: Fetch, repos: Sequence[str], since: datetime) -> list[str]:
    """Return every problem of every listed repository.

    Args:
        fetch: Reads one API path.
        repos: owner/repository names.
        since: Start of the window.
    """
    if not repos:
        return ["no repository listed, so nothing was checked"]
    problems: list[str] = []
    for repo in repos:
        if not valid_name(repo):
            problems.append(f"{repo!r} is not owner/repository")
            continue
        try:
            problems.extend(judge(fetch, repo, since))
        except (ApiError, KeyError, TypeError, ValueError, AttributeError) as exc:
            problems.append(f"{repo} could not be read, so its liveness is unknown: {exc}")
    return problems


def main(argv: Sequence[str] | None = None, fetch: Fetch | None = None, now: datetime | None = None) -> int:
    """Check the listed repositories and print one line per problem.

    Args:
        argv: Command-line arguments without the program name.
        fetch: Reads one API path. The default reads the API with GH_TOKEN.
        now: The end of the window. The default is the current time.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("repos", nargs="*")
    args = parser.parse_args(argv)
    if args.days < 1:
        print("::error::--days must be 1 or more")
        return 1
    if fetch is None:
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            print("::error::GH_TOKEN is empty, so no repository can be read")
            return 1
        fetch = http_fetch(token)
    since = (now or datetime.now(UTC)) - timedelta(days=args.days)
    problems = check(fetch, args.repos, since)
    for problem in problems:
        print(f"::error::{problem}")
    if problems:
        return 1
    print(f"{len(args.repos)} repositories started runs in the last {args.days} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
