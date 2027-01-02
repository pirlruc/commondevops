#!/usr/bin/env python3
"""Check scheduled GitHub Actions workflows for liveness.

Implements GR-CRON-001 ("treat a silent schedule as an incident") and
MTH-SCHED-001 ("a cron is late only after 24 hours past its window").

Scans ``.github/workflows/*.yml`` and ``*.yaml`` for ``on.schedule[].cron``
entries, evaluates each cron over the trailing 400 days to determine the most
recent expected fire time and largest inter-fire period, and queries the GitHub
Actions API for workflow state and latest schedule run. With ``--issue`` one
tracking issue stays open while a schedule has a finding.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from cron_schedule import (
    DEFAULT_LOOKBACK_DAYS,
    parse_cron,
    schedule_window_stats,
)

DEFAULT_GRACE_HOURS = 24.0
HTTP_STATUS_RE = re.compile(rb"^HTTP/[0-9.]+\s+(\d{3})\b")
MAX_RESPONSE_BYTES = 1_048_576
REQUEST_TIMEOUT_SECONDS = 30
ISSUE_MARKER = "<!-- schedule-liveness -->"

Fetcher = Callable[[str, str], tuple[int, dict[str, Any]]]


class ApiError(RuntimeError):
    """Raised when a GitHub API request fails unexpectedly."""


@dataclass(frozen=True)
class WorkflowSchedule:
    """Scheduled workflow discovered under ``.github/workflows``.

    Attributes:
        rel_path (str): POSIX path relative to the repository root.
        basename (str): Workflow filename used in GitHub API URLs.
        crons (tuple[str, ...]): Configured cron expressions.
    """

    rel_path: str
    basename: str
    crons: tuple[str, ...]


@dataclass(frozen=True)
class WorkflowStatus:
    """Live workflow state and latest schedule run from the GitHub API.

    Attributes:
        state (str | None): GitHub workflow state, or None on HTTP 404.
        last_run (dt.datetime | None): Latest schedule run UTC timestamp.
        not_found (bool): True when GitHub returned HTTP 404.
    """

    state: str | None
    last_run: dt.datetime | None
    not_found: bool = False


@dataclass(frozen=True)
class LivenessResult:
    """Evaluation outcome for one scheduled workflow.

    Attributes:
        workflow (WorkflowSchedule): Workflow metadata and crons.
        last_run (dt.datetime | None): Most recent schedule run timestamp.
        latest_fire (dt.datetime | None): Most recent expected fire time.
        period (dt.timedelta | None): Largest inter-fire gap in lookback.
        state (str | None): GitHub workflow state, or None on 404.
        status (str): Short status label for the summary table.
        finding (str | None): Warning message when unhealthy, else None.
    """

    workflow: WorkflowSchedule
    last_run: dt.datetime | None
    latest_fire: dt.datetime | None
    period: dt.timedelta | None
    state: str | None
    status: str
    finding: str | None


def parse_iso_utc(raw: str) -> dt.datetime:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime.

    Args:
        raw (str): ISO-8601 timestamp string (naive values default to UTC).

    Returns:
        dt.datetime: UTC-aware timestamp.

    Raises:
        ValueError: If ``raw`` is empty or invalid ISO-8601.
    """
    text = raw.strip()
    if not text:
        raise ValueError("timestamp must not be empty")
    parsed = dt.datetime.fromisoformat(text)
    return (
        parsed.replace(tzinfo=dt.UTC)
        if parsed.tzinfo is None
        else parsed.astimezone(dt.UTC)
    )


def _format_iso_utc(value: dt.datetime | None) -> str:
    """Format a UTC datetime as ``YYYY-MM-DDTHH:MM:SSZ`` or ``none``.

    Args:
        value (dt.datetime | None): Timestamp to format.

    Returns:
        str: Formatted UTC timestamp or ``"none"``.
    """
    return (
        "none"
        if value is None
        else value.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    )


def _on_mapping(data: object) -> dict[Any, Any] | None:
    """Return the workflow ``on:`` trigger dict, handling PyYAML boolean ``True``.

    Args:
        data (object): Parsed YAML document.

    Returns:
        dict[Any, Any] | None: Mapping under ``on:`` if present, else None.
    """
    if not isinstance(data, dict):
        return None
    triggers = data.get("on")
    if triggers is None:
        triggers = next(
            (val for key, val in data.items() if isinstance(key, bool) and key),
            None,
        )
    return triggers if isinstance(triggers, dict) else None


def _entry_cron(entry: object) -> str | None:
    """Return a stripped cron string from one ``schedule`` list item, or None.

    Args:
        entry (object): Raw item from ``on.schedule``.

    Returns:
        str | None: Non-empty cron expression, or None.
    """
    if not isinstance(entry, dict):
        return None
    raw = entry.get("cron")
    return raw.strip() or None if isinstance(raw, str) else None


def extract_crons(data: object) -> tuple[str, ...]:
    """Collect ``schedule[].cron`` strings from parsed workflow YAML.

    Handles PyYAML parsing an unquoted ``on:`` key as boolean ``True``.

    Args:
        data (object): Parsed YAML document.

    Returns:
        tuple[str, ...]: Non-empty cron expressions declared on the workflow.
    """
    triggers = _on_mapping(data)
    entries = triggers.get("schedule") if triggers is not None else None
    if not isinstance(entries, list):
        return ()
    return tuple(expr for entry in entries if (expr := _entry_cron(entry)) is not None)


def discover_scheduled_workflows(root: Path) -> list[WorkflowSchedule]:
    """Scan ``root/.github/workflows/*.y*ml`` for workflows defining schedules.

    Args:
        root (Path): Repository root directory.

    Returns:
        list[WorkflowSchedule]: Sorted workflows with at least one cron.

    Raises:
        ValueError: If a workflow YAML file fails to parse.
    """
    workflows_dir = root / ".github" / "workflows"
    if not workflows_dir.is_dir():
        return []
    files = sorted(
        (
            p
            for p in (*workflows_dir.glob("*.yml"), *workflows_dir.glob("*.yaml"))
            if p.is_file()
        ),
        key=lambda p: p.name,
    )
    discovered: list[WorkflowSchedule] = []
    for path in files:
        rel_path = path.relative_to(root).as_posix()
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ValueError(f"failed to parse YAML in {rel_path}: {exc}") from exc
        crons = extract_crons(data)
        if crons:
            discovered.append(WorkflowSchedule(rel_path, path.name, crons))
    return discovered


def _decode_json_object(raw: bytes, endpoint: str) -> dict[str, Any]:
    """Decode bounded JSON bytes and verify the root value is a JSON object.

    Args:
        raw (bytes): Raw HTTP response body bytes.
        endpoint (str): API endpoint path included in error messages.

    Returns:
        dict[str, Any]: Decoded JSON object.

    Raises:
        ApiError: If ``raw`` exceeds ``MAX_RESPONSE_BYTES``, is invalid JSON, or
            is not a JSON object.
    """
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ApiError(
            f"GitHub API response exceeded {MAX_RESPONSE_BYTES} bytes for {endpoint}"
        )
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(f"GitHub API request failed for {endpoint}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ApiError(f"GitHub API returned non-object JSON for {endpoint}")
    return payload


def _parse_http_response(raw: bytes) -> tuple[int, bytes] | None:
    """Split ``gh api --include`` output into ``(status_code, body)``, or None.

    Args:
        raw (bytes): Raw stdout captured from ``gh api --include``.

    Returns:
        tuple[int, bytes] | None: Parsed HTTP status code and body bytes, or None.
    """
    sep = b"\r\n\r\n" if b"\r\n\r\n" in raw else b"\n\n"
    if sep not in raw:
        return None
    head, body = raw.split(sep, 1)
    match = HTTP_STATUS_RE.match(head.partition(b"\n")[0])
    return (int(match.group(1)), body) if match else None


def _handle_gh_response(
    proc: subprocess.CompletedProcess[bytes], endpoint: str
) -> tuple[int, dict[str, Any]]:
    """Interpret a completed ``gh api --include`` process into ``(status, payload)``.

    Args:
        proc (subprocess.CompletedProcess[bytes]): Completed ``gh`` subprocess.
        endpoint (str): GitHub REST API path included in error messages.

    Returns:
        tuple[int, dict[str, Any]]: ``(http_status, payload)`` (``(404, {})`` on 404).

    Raises:
        ApiError: On non-404 HTTP errors, missing HTTP headers, or bad JSON.
    """
    parsed = _parse_http_response(proc.stdout)
    if parsed is None:
        detail = proc.stderr.decode("utf-8", errors="replace").strip() or (
            f"gh api exited {proc.returncode} without an HTTP status line"
        )
        raise ApiError(f"GitHub API request failed for {endpoint}: {detail}")
    status, body = parsed
    if status == 404:
        return 404, {}
    if proc.returncode != 0 or status != 200:
        raise ApiError(f"GitHub API HTTP {status} for {endpoint}")
    return status, _decode_json_object(body, endpoint)


def default_fetch(endpoint: str, token: str) -> tuple[int, dict[str, Any]]:
    """Fetch a JSON object from the GitHub REST API via ``gh api --include``.

    Passes ``--include`` so the HTTP status code is parsed directly from the
    wire HTTP status line instead of relying on ``gh`` stderr prose.

    Args:
        endpoint (str): GitHub REST API path (for example ``repos/o/r/...``).
        token (str): GitHub token passed to ``gh`` via ``GH_TOKEN``.

    Returns:
        tuple[int, dict[str, Any]]: ``(http_status, payload)`` (``(404, {})`` on 404).

    Raises:
        ApiError: On non-404 HTTP errors, malformed responses, or CLI failures.
    """
    env = os.environ.copy()
    env["GH_TOKEN"] = token
    cmd = [
        "gh",
        "api",
        "--method",
        "GET",
        "--include",
        "-H",
        "Accept: application/vnd.github+json",
        "-H",
        "X-GitHub-Api-Version: 2022-11-28",
        "--",
        endpoint,
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            check=False,
            env=env,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ApiError(f"GitHub API request failed for {endpoint}: {exc}") from exc
    return _handle_gh_response(proc, endpoint)


def _latest_run_created_at(runs_payload: dict[str, Any]) -> dt.datetime | None:
    """Extract ``workflow_runs[0].created_at`` as UTC datetime if present.

    Args:
        runs_payload (dict[str, Any]): JSON response from the workflow runs API.

    Returns:
        dt.datetime | None: Parsed UTC timestamp, or None when absent.
    """
    runs = runs_payload.get("workflow_runs")
    if not isinstance(runs, list) or not runs:
        return None
    created = runs[0].get("created_at") if isinstance(runs[0], dict) else None
    return parse_iso_utc(created) if isinstance(created, str) else None


def _fetch_ok_or_404(
    endpoint: str, token: str, fetcher: Fetcher
) -> dict[str, Any] | None:
    """Fetch ``endpoint``, returning payload on 200, None on 404, or raising ``ApiError``.

    Args:
        endpoint (str): GitHub REST API path.
        token (str): GitHub token.
        fetcher (Fetcher): Injectable API fetcher callable.

    Returns:
        dict[str, Any] | None: Response payload on HTTP 200, or None on HTTP 404.

    Raises:
        ApiError: If HTTP status is neither 200 nor 404.
    """
    status, data = fetcher(endpoint, token)
    if status == 404:
        return None
    if status != 200:
        raise ApiError(f"GitHub API HTTP {status} for {endpoint}")
    return data


def fetch_workflow_status(
    repo: str,
    basename: str,
    token: str,
    fetcher: Fetcher,
) -> WorkflowStatus:
    """Query GitHub for workflow state and most recent scheduled run.

    Args:
        repo (str): Repository in ``OWNER/NAME`` form.
        basename (str): Workflow filename under ``.github/workflows/``.
        token (str): GitHub token.
        fetcher (Fetcher): Injectable API fetcher callable.

    Returns:
        WorkflowStatus: Workflow state, latest schedule run, or 404 marker.
    """
    quoted = urllib.parse.quote(basename, safe="")
    wf_path = f"repos/{repo}/actions/workflows/{quoted}"
    wf_data = _fetch_ok_or_404(wf_path, token, fetcher)
    if wf_data is None:
        return WorkflowStatus(None, None, not_found=True)
    runs_data = _fetch_ok_or_404(
        f"{wf_path}/runs?event=schedule&per_page=1", token, fetcher
    )
    if runs_data is None:
        return WorkflowStatus(None, None, not_found=True)
    return WorkflowStatus(
        str(wf_data.get("state") or "unknown"),
        _latest_run_created_at(runs_data),
        not_found=False,
    )


def _staleness_finding(
    last_run: dt.datetime | None,
    latest_fire: dt.datetime | None,
    period: dt.timedelta | None,
    now: dt.datetime,
    grace: dt.timedelta,
) -> tuple[str | None, str | None]:
    """Return ``(status_tag, message)`` when a schedule is stale or never ran.

    Args:
        last_run (dt.datetime | None): Most recent schedule run timestamp.
        latest_fire (dt.datetime | None): Most recent expected fire time.
        period (dt.timedelta | None): Largest inter-fire gap in lookback.
        now (dt.datetime): Reference UTC timestamp.
        grace (dt.timedelta): Grace duration added to ``2 * period``.

    Returns:
        tuple[str | None, str | None]: ``(status_tag, message)`` or ``(None, None)``.
    """
    if latest_fire is None or period is None:
        return (
            "no_fire",
            f"cron did not fire within the last {DEFAULT_LOOKBACK_DAYS} days",
        )
    if last_run is None:
        return (
            "never_run",
            f"no schedule run found (expected latest fire {_format_iso_utc(latest_fire)})",
        )
    budget = 2 * period + grace
    age = now.astimezone(dt.UTC) - last_run
    if age > budget:
        age_h = age.total_seconds() / 3600
        budget_h = budget.total_seconds() / 3600
        return (
            "stale",
            (
                f"last schedule run {_format_iso_utc(last_run)} ({age_h:.1f}h ago) "
                f"exceeds 2*period+grace ({budget_h:.1f}h)"
            ),
        )
    return None, None


def _workflow_issues(
    status: WorkflowStatus,
    latest_fire: dt.datetime | None,
    period: dt.timedelta | None,
    now: dt.datetime,
    grace: dt.timedelta,
) -> tuple[list[str], list[str]]:
    """Return ``(status_tags, finding_messages)`` for an existing workflow.

    Args:
        status (WorkflowStatus): Live state and latest run from GitHub.
        latest_fire (dt.datetime | None): Most recent expected fire time.
        period (dt.timedelta | None): Largest inter-fire gap in lookback.
        now (dt.datetime): Reference UTC timestamp.
        grace (dt.timedelta): Grace duration added to ``2 * period``.

    Returns:
        tuple[list[str], list[str]]: Collected status tags and warning messages.
    """
    tags: list[str] = []
    msgs: list[str] = []
    if status.state != "active":
        state_label = status.state or "unknown"
        tags.append(state_label)
        msgs.append(f"workflow state is {state_label} (expected active)")
    stale_tag, stale_msg = _staleness_finding(
        status.last_run, latest_fire, period, now, grace
    )
    if stale_tag is not None and stale_msg is not None:
        tags.append(stale_tag)
        msgs.append(stale_msg)
    return tags, msgs


def evaluate_workflow(
    workflow: WorkflowSchedule,
    status: WorkflowStatus,
    now: dt.datetime,
    grace: dt.timedelta,
) -> LivenessResult:
    """Evaluate liveness and state for one scheduled workflow.

    Args:
        workflow (WorkflowSchedule): Workflow metadata and cron expressions.
        status (WorkflowStatus): Live state and latest run from GitHub.
        now (dt.datetime): Reference UTC timestamp.
        grace (dt.timedelta): Grace duration added to ``2 * period``.

    Returns:
        LivenessResult: Summary row fields and optional warning finding.
    """
    latest_fire, period = schedule_window_stats(
        list(map(parse_cron, workflow.crons)), now
    )
    if status.not_found:
        return LivenessResult(
            workflow,
            None,
            latest_fire,
            period,
            None,
            "not_found (404)",
            "workflow not found on GitHub (HTTP 404)",
        )
    tags, msgs = _workflow_issues(status, latest_fire, period, now, grace)
    return LivenessResult(
        workflow,
        status.last_run,
        latest_fire,
        period,
        status.state,
        ", ".join(tags) if tags else "ok",
        "; ".join(msgs) if msgs else None,
    )


def check_workflows(
    workflows: Sequence[WorkflowSchedule],
    *,
    repo: str,
    token: str,
    now: dt.datetime,
    grace: dt.timedelta,
    fetcher: Fetcher = default_fetch,
) -> list[LivenessResult]:
    """Fetch status and evaluate liveness for each scheduled workflow.

    Args:
        workflows (Sequence[WorkflowSchedule]): Workflows to inspect.
        repo (str): Repository in ``OWNER/NAME`` form.
        token (str): GitHub token.
        now (dt.datetime): Reference UTC timestamp.
        grace (dt.timedelta): Grace duration added to ``2 * period``.
        fetcher (Fetcher): Injectable API fetcher callable.

    Returns:
        list[LivenessResult]: Results matching ``workflows`` order.
    """
    return [
        evaluate_workflow(
            wf,
            fetch_workflow_status(repo, wf.basename, token, fetcher),
            now,
            grace,
        )
        for wf in workflows
    ]


def render_summary_table(results: Sequence[LivenessResult]) -> str:
    """Render a GitHub step summary markdown table for liveness results.

    Args:
        results (Sequence[LivenessResult]): Evaluated workflow results.

    Returns:
        str: Markdown table with trailing newline.
    """
    header = [
        "## Schedule Liveness",
        "",
        "| Workflow | Cron | Last schedule run | Expected latest fire | Status |",
        "| --- | --- | --- | --- | --- |",
    ]
    rows = [
        f"| `{item.workflow.rel_path}` | `{', '.join(item.workflow.crons)}` "
        f"| {_format_iso_utc(item.last_run)} "
        f"| {_format_iso_utc(item.latest_fire)} | {item.status} |"
        for item in results
    ]
    return "\n".join([*header, *rows]) + "\n"


def write_step_summary(
    results: Sequence[LivenessResult], summary_path: str | None
) -> None:
    """Append the markdown summary table to ``summary_path`` when configured.

    Args:
        results (Sequence[LivenessResult]): Evaluated workflow results.
        summary_path (str | None): Path from ``GITHUB_STEP_SUMMARY``, or None.
    """
    if not summary_path:
        return
    with Path(summary_path).open("a", encoding="utf-8") as handle:
        handle.write(render_summary_table(results))


def build_parser() -> argparse.ArgumentParser:
    """Return the CLI argument parser.

    Returns:
        argparse.ArgumentParser: Configured parser for schedule liveness CLI.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", nargs="?", default=".", help="Repository root directory (default: .)"
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="GitHub repository OWNER/NAME (default: GITHUB_REPOSITORY)",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="Reference ISO-8601 timestamp (default: current UTC time)",
    )
    parser.add_argument(
        "--grace-hours",
        type=float,
        default=DEFAULT_GRACE_HOURS,
        help="Grace window in hours added to 2*period (default: 24)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 when any liveness finding is reported",
    )
    parser.add_argument(
        "--issue",
        action="store_true",
        help="Keep one tracking issue open while there is a finding, through gh",
    )
    return parser


def _first_non_empty(values: Sequence[str | None]) -> str:
    """Return the first non-empty stripped string from ``values``.

    Args:
        values (Sequence[str | None]): Candidate string values in priority order.

    Returns:
        str: First non-blank stripped value, or ``""``.
    """
    return next((v.strip() for v in values if v and v.strip()), "")


def _resolve_api_config(repo_arg: str | None) -> tuple[str, str]:
    """Resolve repository and token from CLI args and environment.

    Args:
        repo_arg (str | None): Explicit ``--repo`` CLI argument, if supplied.

    Returns:
        tuple[str, str]: ``(repo, token)``.

    Raises:
        ValueError: If ``repo`` is not ``OWNER/NAME`` or no token is configured.
    """
    repo = _first_non_empty((repo_arg, os.environ.get("GITHUB_REPOSITORY")))
    if len(parts := repo.split("/")) != 2 or not all(parts):
        raise ValueError(
            "repository must be set as OWNER/NAME via --repo or GITHUB_REPOSITORY"
        )
    token = _first_non_empty(
        (os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_TOKEN"))
    )
    if not token:
        raise ValueError("GitHub token missing: set GH_TOKEN or GITHUB_TOKEN")
    return repo, token


def _emit_results(results: Sequence[LivenessResult], strict: bool) -> int:
    """Write summary, print GitHub warning annotations, and return exit code.

    Args:
        results (Sequence[LivenessResult]): Evaluated workflow results.
        strict (bool): When True, return 1 if any finding was emitted.

    Returns:
        int: Process exit status (0 or 1).
    """
    write_step_summary(results, os.environ.get("GITHUB_STEP_SUMMARY"))
    findings = [item for item in results if item.finding is not None]
    for item in findings:
        print(f"::warning file={item.workflow.rel_path}::{item.finding}")
    if not findings:
        print(f"schedule liveness ok ({len(results)} scheduled workflows checked)")
        return 0
    return 1 if strict else 0


def sync_issue(repo: str, results: Sequence[LivenessResult]) -> None:
    """Open or update one issue for the findings, and close it when there is none.

    Args:
        repo (str): Repository in ``OWNER/NAME`` form.
        results (Sequence[LivenessResult]): Evaluated workflow results.

    Raises:
        OSError: ``gh`` cannot start.
        subprocess.SubprocessError: ``gh`` failed or did not answer in time.
    """
    # Only --issue needs it, and a checkout of the check alone does not have it.
    from tracking_issues import Reminder, sync

    lines = [f"- `{item.workflow.rel_path}`: {item.finding}" for item in results if item.finding]
    body = "\n".join(
        [ISSUE_MARKER, "These schedules do not run as their cron says.", "", *lines, "",
         "This issue closes when every schedule runs again."]
    )
    wanted = [Reminder("A scheduled workflow stopped running", body, ISSUE_MARKER)] if lines else []
    sync(repo, wanted, ISSUE_MARKER, "Every schedule runs again.", dry_run=False)


def _parse_now_and_grace(
    now_raw: str | None, grace_hours: float
) -> tuple[dt.datetime, dt.timedelta]:
    """Validate and parse ``--now`` and ``--grace-hours`` CLI options.

    Args:
        now_raw (str | None): Optional ISO-8601 timestamp string.
        grace_hours (float): Non-negative grace duration in hours.

    Returns:
        tuple[dt.datetime, dt.timedelta]: Parsed ``(now, grace)`` pair.

    Raises:
        ValueError: If ``grace_hours`` is negative or ``now_raw`` is invalid.
    """
    if grace_hours < 0:
        raise ValueError(f"--grace-hours must be non-negative, got {grace_hours}")
    now = parse_iso_utc(now_raw) if now_raw is not None else dt.datetime.now(dt.UTC)
    return now, dt.timedelta(hours=grace_hours)


def main(argv: list[str] | None = None, *, fetcher: Fetcher | None = None) -> int:
    """Run the schedule liveness check CLI and return the process exit code.

    Args:
        argv (list[str] | None): CLI arguments excluding program name.
        fetcher (Fetcher | None): Optional injectable HTTP fetcher for tests.

    Returns:
        int: 0 on pass or non-strict findings, 1 on strict findings, 2 on error.
    """
    args = build_parser().parse_args(argv)
    try:
        now, grace = _parse_now_and_grace(args.now, args.grace_hours)
        workflows = discover_scheduled_workflows(Path(args.root))
        if not workflows:
            print("No scheduled workflows found.")
            return 0
        repo, token = _resolve_api_config(args.repo)
        results = check_workflows(
            workflows,
            repo=repo,
            token=token,
            now=now,
            grace=grace,
            fetcher=fetcher or default_fetch,
        )
        if args.issue:
            sync_issue(repo, results)
    except (ApiError, ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return _emit_results(results, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
