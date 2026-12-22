"""The entry point and the API reader of the fleet liveness check (CMN-FLEETLIVE-001).

Without a token nothing can be read, so the check fails before any request.
The reader goes through gh, and a failed call or an answer that is not JSON
raises instead of returning an empty list that would look live.
"""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from typing import Any

import check_fleet_liveness as cfl
import pytest

NOW = datetime(2026, 12, 22, tzinfo=UTC)


def dead(path: str) -> Any:
    """Commits and no runs for any repository."""
    return {"total_count": 0} if "/actions/runs" in path else [{"sha": "c"}]


def quiet(path: str) -> Any:
    """No commits, no runs and no pull requests."""
    return {"total_count": 0} if "/actions/runs" in path else []


def ran(code: int, out: str, err: str = "") -> cfl.Runner:
    """Return a runner that answers every command the same way."""

    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert command[:2] == ["gh", "api"]
        return subprocess.CompletedProcess(command, code, out, err)

    return run


def test_main_needs_a_token_and_a_window(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """No token and a zero window stop before any request."""
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert cfl.main(["o/r"]) == 1
    assert cfl.main(["--days", "0", "o/r"], fetch=quiet) == 1
    out = capsys.readouterr().out
    assert "GH_TOKEN is empty" in out
    assert "--days must be 1 or more" in out


def test_main_reports_each_problem(capsys: pytest.CaptureFixture[str]) -> None:
    """One error line per problem, then exit 1."""
    assert cfl.main(["o/r"], fetch=dead, now=NOW) == 1
    assert capsys.readouterr().out.startswith("::error::o/r has commits")


def test_main_reads_with_gh_when_the_token_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """With GH_TOKEN set, the default reader is gh."""
    monkeypatch.setenv("GH_TOKEN", "t")
    monkeypatch.setattr(cfl, "gh_fetch", quiet)
    assert cfl.main(["o/r"], now=NOW) == 0


def test_gh_fetch_reads_json() -> None:
    """The output of gh api is parsed."""
    assert cfl.gh_fetch("repos/o/r", run=ran(0, '{"total_count": 1}')) == {"total_count": 1}


@pytest.mark.parametrize(("code", "out", "err", "says"), [(1, "", "HTTP 500", "HTTP 500"), (0, "<html>", "", "Expecting value")])
def test_gh_fetch_errors_are_api_errors(code: int, out: str, err: str, says: str) -> None:
    """A failed call and an answer that is not JSON both raise ApiError."""
    with pytest.raises(cfl.ApiError, match=says):
        cfl.gh_fetch("repos/o/r", run=ran(code, out, err))
