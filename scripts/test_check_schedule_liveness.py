"""Tests for scheduled workflow discovery, evaluation, and CLI liveness checks."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import check_schedule_liveness as liveness
import pytest

UTC = dt.UTC
EVAL_NOW = dt.datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
GRACE = dt.timedelta(hours=24)
DAILY_WF = liveness.WorkflowSchedule(
    rel_path=".github/workflows/daily.yml",
    basename="daily.yml",
    crons=("13 4 * * *",),
)
FEB31_WF = liveness.WorkflowSchedule(
    rel_path=".github/workflows/feb31.yml",
    basename="feb31.yml",
    crons=("0 0 31 2 *",),
)


def _write_workflow(root: Path, filename: str, content: str) -> Path:
    """Write a workflow file under ``root/.github/workflows``.

    Args:
        root (Path): Temporary repository root directory.
        filename (str): Workflow filename inside ``.github/workflows``.
        content (str): Raw YAML text to write.

    Returns:
        Path: Path to the written workflow file.
    """
    wf_dir = root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    path = wf_dir / filename
    path.write_text(content, encoding="utf-8")
    return path


def _make_fetcher(
    routes: dict[str, tuple[int, dict[str, Any]]],
) -> liveness.Fetcher:
    """Return an in-memory fetcher matching URL suffixes or exact URLs.

    Args:
        routes (dict[str, tuple[int, dict[str, Any]]]): Map of URL or suffix to response.

    Returns:
        liveness.Fetcher: Callable matching the ``Fetcher`` protocol.
    """

    def _fetch(url: str, token: str) -> tuple[int, dict[str, Any]]:
        """Look up a canned HTTP response by exact URL or suffix."""
        assert token
        if url in routes:
            return routes[url]
        for suffix, response in routes.items():
            if url.endswith(suffix):
                return response
        raise AssertionError(f"unexpected URL requested: {url}")

    return _fetch


def _clear_github_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove GitHub token, repository, and summary environment variables.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    for key in ("GH_TOKEN", "GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(key, raising=False)


def test_yaml_discovery_handles_boolean_on_and_no_schedule(tmp_path: Path) -> None:
    """PyYAML parses unquoted ``on:`` as True; workflows without schedules skip.

    Args:
        tmp_path (Path): Pytest temporary directory.
    """
    _write_workflow(
        tmp_path,
        "scheduled.yml",
        "name: Daily\non:\n  schedule:\n    - cron: '13 4 * * *'\n",
    )
    _write_workflow(
        tmp_path,
        "quoted-on.yaml",
        "name: Weekly\n'on':\n  schedule:\n    - cron: '18 6 * * 1'\n"
        "    - cron: ''\n    - cron: 123\n    - not-a-dict\n",
    )
    _write_workflow(
        tmp_path, "no-schedule.yml", "name: Push\non:\n  push:\n    branches: [main]\n"
    )
    _write_workflow(tmp_path, "no-on.yml", "name: NoOn\njobs: {}\n")
    _write_workflow(tmp_path, "list-on.yml", "name: List\non: [push, pull_request]\n")
    _write_workflow(tmp_path, "empty.yml", "")
    _write_workflow(tmp_path, "notes.txt", "ignored\n")
    (tmp_path / ".github" / "workflows" / "dir.yml").mkdir()

    found = liveness.discover_scheduled_workflows(tmp_path)
    assert [(w.rel_path, w.crons) for w in found] == [
        (".github/workflows/quoted-on.yaml", ("18 6 * * 1",)),
        (".github/workflows/scheduled.yml", ("13 4 * * *",)),
    ]


def test_discover_invalid_yaml_and_missing_dir(tmp_path: Path) -> None:
    """Missing workflows directory returns []; invalid YAML raises ValueError.

    Args:
        tmp_path (Path): Pytest temporary directory.
    """
    assert liveness.discover_scheduled_workflows(tmp_path) == []
    _write_workflow(tmp_path, "broken.yml", "on: [\n")
    with pytest.raises(ValueError, match="failed to parse YAML"):
        liveness.discover_scheduled_workflows(tmp_path)


@pytest.mark.parametrize(
    ("workflow", "status", "expected_label", "expected_substrings"),
    [
        (
            DAILY_WF,
            liveness.WorkflowStatus(
                "active", dt.datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
            ),
            "ok",
            (),
        ),
        (
            DAILY_WF,
            liveness.WorkflowStatus(
                "active", dt.datetime(2026, 12, 2, 11, 0, tzinfo=UTC)
            ),
            "stale",
            ("exceeds 2*period+grace",),
        ),
        (
            DAILY_WF,
            liveness.WorkflowStatus("active", None),
            "never_run",
            ("no schedule run found",),
        ),
        (
            DAILY_WF,
            liveness.WorkflowStatus(
                "disabled_inactivity", dt.datetime(2026, 12, 5, 4, 13, tzinfo=UTC)
            ),
            "disabled_inactivity",
            ("disabled_inactivity",),
        ),
        (
            DAILY_WF,
            liveness.WorkflowStatus("disabled_inactivity", None),
            "disabled_inactivity, never_run",
            ("disabled_inactivity", "no schedule run found"),
        ),
        (
            DAILY_WF,
            liveness.WorkflowStatus(None, None, not_found=True),
            "not_found (404)",
            ("404",),
        ),
        (
            FEB31_WF,
            liveness.WorkflowStatus("active", None),
            "no_fire",
            ("400 days",),
        ),
    ],
)
def test_evaluate_workflow_cases(
    workflow: liveness.WorkflowSchedule,
    status: liveness.WorkflowStatus,
    expected_label: str,
    expected_substrings: tuple[str, ...],
) -> None:
    """Evaluation covers fresh, stale, never-run, inactive, 404, and no-fire.

    Args:
        workflow (liveness.WorkflowSchedule): Workflow metadata and crons.
        status (liveness.WorkflowStatus): Mocked GitHub workflow state.
        expected_label (str): Expected short status label.
        expected_substrings (tuple[str, ...]): Expected phrases in ``finding``.
    """
    result = liveness.evaluate_workflow(workflow, status, EVAL_NOW, GRACE)
    assert result.status == expected_label
    if not expected_substrings:
        assert result.finding is None
        return
    assert result.finding is not None
    assert all(sub in result.finding for sub in expected_substrings)


def test_main_strict_warnings_404_and_summary_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI writes summary table, emits warnings, and honours ``--strict``.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    _write_workflow(
        tmp_path, "fresh.yml", "on:\n  schedule:\n    - cron: '13 4 * * *'\n"
    )
    _write_workflow(
        tmp_path, "stale.yml", "on:\n  schedule:\n    - cron: '18 6 * * 1'\n"
    )
    _write_workflow(
        tmp_path, "missing.yml", "on:\n  schedule:\n    - cron: '0 5 * * *'\n"
    )
    summary_file = tmp_path / "summary.md"
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("GITHUB_REPOSITORY", "pirlruc/example")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))
    fetcher = _make_fetcher(
        {
            "/workflows/fresh.yml": (200, {"state": "active"}),
            "/workflows/fresh.yml/runs?event=schedule&per_page=1": (
                200,
                {"workflow_runs": [{"created_at": "2026-12-05T04:14:00Z"}]},
            ),
            "/workflows/stale.yml": (200, {"state": "disabled_inactivity"}),
            "/workflows/stale.yml/runs?event=schedule&per_page=1": (
                200,
                {"workflow_runs": [{"created_at": "2026-10-30T06:18:00Z"}]},
            ),
            "/workflows/missing.yml": (404, {}),
        }
    )

    rc = liveness.main(
        [str(tmp_path), "--now", "2026-12-05T12:00:00Z"], fetcher=fetcher
    )
    out = capsys.readouterr().out
    assert (rc, "::warning file=.github/workflows/stale.yml::" in out) == (0, True)
    assert "::warning file=.github/workflows/missing.yml::" in out
    assert "fresh.yml" not in out

    summary = summary_file.read_text(encoding="utf-8")
    expected_tokens = (
        "| Workflow | Cron | Last schedule run | Expected latest fire | Status |",
        "`.github/workflows/fresh.yml`",
        "| ok |",
        "disabled_inactivity, stale",
        "not_found (404)",
    )
    assert all(token in summary for token in expected_tokens)
    assert (
        liveness.main(
            [str(tmp_path), "--now", "2026-12-05T12:00:00Z", "--strict"],
            fetcher=fetcher,
        )
        == 1
    )


def test_main_no_scheduled_workflows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Missing workflows dir and unscheduled workflows both exit 0.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    _clear_github_env(monkeypatch)
    assert liveness.main([str(tmp_path)]) == 0
    assert "No scheduled workflows found." in capsys.readouterr().out

    _write_workflow(tmp_path, "ci.yml", "on:\n  push:\n")
    assert liveness.main([str(tmp_path)]) == 0
    assert "No scheduled workflows found." in capsys.readouterr().out


def test_main_healthy_strict_exits_zero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """All-healthy scheduled workflows exit 0 even with ``--strict``.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    _clear_github_env(monkeypatch)
    _write_workflow(tmp_path, "ok.yml", "on:\n  schedule:\n    - cron: '0 4 * * *'\n")
    monkeypatch.setenv("GITHUB_TOKEN", "tok")
    fetcher = _make_fetcher(
        {
            "/workflows/ok.yml": (200, {"state": "active"}),
            "/workflows/ok.yml/runs?event=schedule&per_page=1": (
                200,
                {"workflow_runs": [{"created_at": "2026-12-05T04:01:00Z"}]},
            ),
        }
    )
    rc = liveness.main(
        [
            str(tmp_path),
            "--repo",
            "pirlruc/example",
            "--now",
            "2026-12-05T12:00:00",
            "--strict",
        ],
        fetcher=fetcher,
    )
    assert rc == 0
    assert (
        "schedule liveness ok (1 scheduled workflows checked)"
        in capsys.readouterr().out
    )


@pytest.mark.parametrize(
    ("extra_args", "expected_err"),
    [
        ([], "OWNER/NAME"),
        (["--repo", "pirlruc/example"], "token missing"),
        (["--grace-hours", "-1"], "non-negative"),
        (["--now", ""], "error:"),
    ],
)
def test_main_usage_errors_exit_two(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra_args: list[str],
    expected_err: str,
) -> None:
    """Invalid CLI options or missing config exit with status 2.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
        extra_args (list[str]): Extra CLI flags beyond root directory.
        expected_err (str): Expected substring in stderr output.
    """
    _clear_github_env(monkeypatch)
    _write_workflow(tmp_path, "s.yml", "on:\n  schedule:\n    - cron: '0 4 * * *'\n")
    assert liveness.main([str(tmp_path), *extra_args]) == 2
    assert expected_err in capsys.readouterr().err
