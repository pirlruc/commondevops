#!/usr/bin/env python3
"""Fail when a status:done manifest id still has an open GitHub issue.

Token-optional (CMN-RECON-001). With no GH_TOKEN / GITHUB_TOKEN, print the gap
and exit 0. Does not treat a missing network call as a pass of the comparison.

The push to main starts seconds after a merge, and the issue sync follows it.
``--wait-minutes`` repeats the lookup until the issues close or the time is over.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

import yaml

POLL_SECONDS = 30.0
pause = time.sleep


def _walk_done_ids(node: object, found: list[str]) -> None:
    """Recursively collect ids of mappings marked ``status: done``.

    Args:
        node: Parsed YAML object node (dict, list, or scalar).
        found: Accumulator list of matching manifest ids.
    """
    if isinstance(node, dict):
        if node.get("status") == "done" and isinstance(node.get("id"), str):
            found.append(node["id"])
        for value in node.values():
            _walk_done_ids(value, found)
    elif isinstance(node, list):
        for item in node:
            _walk_done_ids(item, found)


def done_ids(path: str) -> list[str]:
    """Return every manifest id marked ``status: done`` in ``path``.

    Args:
        path: Path to ``docs/issues.yml``.

    Returns:
        List of issue ids whose manifest status is ``done``.
    """
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    found: list[str] = []
    _walk_done_ids(data, found)
    return found


def _fetch_issues_page(
    repo: str, env: dict[str, str], page: int
) -> list[dict[str, object]]:
    """Fetch one page of open GitHub issues via ``gh api``.

    Args:
        repo: GitHub repository in ``OWNER/NAME`` form.
        env: Process environment containing ``GH_TOKEN``.
        page: 1-based pagination index.

    Returns:
        List of raw GitHub issue payload dicts.
    """
    completed = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repo}/issues?state=open&per_page=100&page={page}",
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    if completed.returncode != 0:
        raise SystemExit(completed.stderr.strip() or "gh api failed")
    payload = json.loads(completed.stdout)
    if not isinstance(payload, list):
        raise SystemExit("GitHub issues payload was not a list")
    return payload


def open_titles(repo: str, token: str) -> list[str]:
    """List open issue titles via the gh CLI, which the CI runner already has.

    Args:
        repo: GitHub repository in ``OWNER/NAME`` form.
        token: GitHub token passed to ``gh`` via ``GH_TOKEN``.

    Returns:
        Titles of all open non-PR issues in ``repo``.
    """
    titles: list[str] = []
    page = 1
    env = os.environ.copy()
    env["GH_TOKEN"] = token
    while True:
        payload = _fetch_issues_page(repo, env, page)
        if not payload:
            break
        titles.extend(
            str(item.get("title") or "")
            for item in payload
            if "pull_request" not in item
        )
        if len(payload) < 100:
            break
        page += 1
    return titles


def _resolve_lookup_config(manifest: str) -> tuple[str, str] | None:
    """Return ``(repo, token)`` or print the skip reason and return None.

    Args:
        manifest: Path to the manifest YAML file.

    Returns:
        ``(repo, token)`` pair when lookup can proceed, otherwise None.
    """
    if not os.path.isfile(manifest):
        print(f"note: {manifest} absent; skipping done-vs-open")
        return None
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if not token:
        print("no token — done-vs-open lookup did not run")
        return None
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not repo:
        print("no GITHUB_REPOSITORY — done-vs-open lookup did not run")
        return None
    return repo, token


def still_open(repo: str, token: str, ids: list[str], wait_seconds: float) -> list[str]:
    """Return the done ids that stay open until the time is over.

    Args:
        repo: GitHub repository in ``OWNER/NAME`` form.
        token: GitHub token.
        ids: Manifest ids whose status is ``done``.
        wait_seconds: How long to repeat the lookup.

    Returns:
        The ids that an open issue still names. Empty when all are closed.
    """
    deadline = time.monotonic() + wait_seconds
    while True:
        titles = open_titles(repo, token)
        stale = [item for item in ids if any(f"[{item}]" in title for title in titles)]
        left = deadline - time.monotonic()
        if not stale or left <= 0:
            return stale
        print(f"waiting for the issue sync ({left:.0f} s left): {', '.join(stale)}", flush=True)
        pause(min(POLL_SECONDS, left))


def main(argv: list[str]) -> int:
    """Compare done manifest ids against open GitHub issues.

    Args:
        argv: Command line without the program name.

    Returns:
        0 when no done id is still open (or lookup skipped), 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", default="docs/issues.yml")
    parser.add_argument("--wait-minutes", type=float, default=0)
    options = parser.parse_args(argv)
    config = _resolve_lookup_config(options.manifest)
    if config is None:
        return 0
    ids = done_ids(options.manifest)
    try:
        stale = still_open(*config, ids, options.wait_minutes * 60)
    except (OSError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(f"error: GitHub issue lookup failed: {exc}", file=sys.stderr)
        return 1
    if not stale:
        print(f"done-vs-open: {len(ids)} done ids, none still open")
        return 0
    print("done manifest ids still open:", ", ".join(stale), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
