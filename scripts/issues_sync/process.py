# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""GitHub CLI process helpers: retry, JSON, and repo slug inference."""

from __future__ import annotations

import json
import re
import subprocess
import time
from typing import Any, NoReturn

from issues_sync.retry import (
    RETRY_ATTEMPTS,
    WRITE_DELAY_SECONDS,
    is_retryable,
    retry_sleep_seconds,
)

# A repository name may hold dots, such as .github (GS-BUG-05).
GITHUB_SLUG = re.compile(r"(?:github\.com[:/])(?P<owner>[^/]+)/(?P<name>[^/\s]+?)(?:\.git)?/?$")

__all__ = [
    "WRITE_DELAY_SECONDS",
    "gh_json",
    "infer_repo",
    "is_retryable",
    "repo_parts",
    "run",
]


def _invoke(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Run ``cmd`` once, capturing stdout/stderr."""
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def _try_with_retries(cmd: list[str], attempts: int) -> subprocess.CompletedProcess[str]:
    """Invoke ``cmd`` up to ``attempts`` times on retryable failures."""
    result = _invoke(cmd)
    for attempt in range(1, attempts):
        if result.returncode == 0:
            return result
        output = result.stderr or result.stdout
        if not is_retryable(output):
            return result
        time.sleep(retry_sleep_seconds(attempt, output))
        result = _invoke(cmd)
    return result


def _raise_cmd_failed(cmd: list[str], result: subprocess.CompletedProcess[str]) -> NoReturn:
    """Raise ``RuntimeError`` with the command and captured output."""
    joined = " ".join(cmd)
    last_err = result.stderr or result.stdout
    raise RuntimeError(f"cmd failed ({result.returncode}): {joined}\n{last_err}")


def run(cmd: list[str], check: bool = True, retry: bool = True) -> str:
    """Run ``cmd``; retry rate-limit failures with linear backoff.

    Pass ``retry=False`` for mutations (``gh issue create`` / ``edit`` / ``close``)
    so a server-side success with a retryable-looking transport error cannot
    duplicate an issue with the same ``[ID]``.
    """
    result = _try_with_retries(cmd, RETRY_ATTEMPTS if retry else 1)
    if result.returncode == 0:
        return result.stdout.strip()
    if not check:
        return (result.stdout or "").strip()
    _raise_cmd_failed(cmd, result)


def gh_json(args: list[str]) -> Any:
    """Run ``gh`` and parse JSON stdout, or return None when empty."""
    out = run(["gh"] + args)
    return json.loads(out) if out else None


def repo_parts(repo: str) -> tuple[str, str]:
    """Split ``owner/name``."""
    owner, name = repo.split("/", 1)
    return owner, name


def infer_repo() -> str | None:
    """Derive owner/name from a GitHub origin remote."""
    url = run(["git", "remote", "get-url", "origin"], check=False)
    match = GITHUB_SLUG.search(url or "")
    return f"{match.group('owner')}/{match.group('name')}" if match else None
