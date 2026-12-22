"""A repository that starts no runs is reported from outside it (CMN-FLEETLIVE-001)."""

from __future__ import annotations

import io
import json
import urllib.error
from datetime import UTC, datetime
from typing import Any

import check_fleet_liveness as cfl
import pytest

NOW = datetime(2026, 12, 22, tzinfo=UTC)
SINCE = "2026-12-15T00:00:00Z"


def api(commits: list[Any], runs: int, pulls: list[Any], suites: dict[str, int]) -> cfl.Fetch:
    """Return a fake API for one repository named o/r."""

    def fetch(path: str) -> Any:
        if path.startswith("repos/o/r/commits?"):
            assert f"since={SINCE}" in path
            return commits
        if path.startswith("repos/o/r/actions/runs?"):
            return {"total_count": runs}
        if path.startswith("repos/o/r/pulls?"):
            return pulls
        if "/check-suites" in path:
            return {"total_count": suites[path.split("/")[4]]}
        raise cfl.ApiError(f"unexpected {path}")

    return fetch


def merged(number: int, sha: str, when: str = "2026-12-20T10:00:00Z") -> dict[str, Any]:
    """A merged pull request."""
    return {"number": number, "merged_at": when, "head": {"sha": sha}}


def test_a_live_repository_passes(capsys: pytest.CaptureFixture[str]) -> None:
    """Commits, runs, and checked merges."""
    fetch = api([{"sha": "c"}], 4, [merged(1, "a" * 40), {"number": 2, "merged_at": None, "head": {"sha": "b"}}], {"a" * 40: 2})
    assert cfl.main(["--days", "7", "o/r"], fetch=fetch, now=NOW) == 0
    assert "1 repositories started runs" in capsys.readouterr().out


def test_commits_without_runs_fail() -> None:
    """The outage the check exists for."""
    fetch = api([{"sha": "c"}], 0, [], {})
    assert cfl.check(fetch, ["o/r"], NOW.replace(day=15)) == [f"o/r has commits since {SINCE} but no workflow run"]


def test_a_quiet_repository_passes() -> None:
    """No commits and no runs is a quiet week, not an outage."""
    assert cfl.check(api([], 0, [], {}), ["o/r"], NOW.replace(day=15)) == []


def test_a_merge_without_a_check_suite_fails() -> None:
    """A merged head that nothing checked is reported. An older merge is not read."""
    pulls = [merged(7, "d" * 40), merged(3, "e" * 40, when="2026-12-01T00:00:00Z")]
    problems = cfl.check(api([{"sha": "c"}], 3, pulls, {"d" * 40: 0}), ["o/r"], NOW.replace(day=15))
    assert problems == ["o/r merged pull request #7, whose head dddddddddddd has no check suite"]


@pytest.mark.parametrize("bad", [cfl.ApiError("HTTP 500"), KeyError("total_count")])
def test_an_api_error_fails_closed(bad: Exception) -> None:
    """Unknown is not live."""

    def fetch(path: str) -> Any:
        raise bad

    [problem] = cfl.check(fetch, ["o/r"], NOW)
    assert problem.startswith("o/r could not be read, so its liveness is unknown")


def test_names_and_lists_are_checked() -> None:
    """A bad name and an empty list are errors."""
    assert cfl.check(api([], 0, [], {}), [], NOW) == ["no repository listed, so nothing was checked"]
    assert cfl.check(api([], 0, [], {}), ["o/r/x"], NOW) == ["'o/r/x' is not owner/repository"]


def test_main_needs_a_token_and_a_window(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """No token and a zero window stop before any request."""
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert cfl.main(["o/r"]) == 1
    assert cfl.main(["--days", "0", "o/r"], fetch=api([], 0, [], {})) == 1
    out = capsys.readouterr().out
    assert "GH_TOKEN is empty" in out
    assert "--days must be 1 or more" in out


def test_main_reports_each_problem(capsys: pytest.CaptureFixture[str]) -> None:
    """One error line per problem, then exit 1."""
    assert cfl.main(["o/r"], fetch=api([{"sha": "c"}], 0, [], {}), now=NOW) == 1
    assert capsys.readouterr().out.startswith("::error::o/r has commits")


def test_http_fetch_sends_the_token_and_reads_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real fetch reads JSON and turns a network error into an ApiError."""
    seen: dict[str, Any] = {}

    def urlopen(request: Any, timeout: int) -> io.BytesIO:
        seen["auth"] = request.get_header("Authorization")
        seen["url"] = request.full_url
        return io.BytesIO(json.dumps({"total_count": 1}).encode())

    monkeypatch.setattr(cfl.urllib.request, "urlopen", urlopen)
    assert cfl.http_fetch("t")("repos/o/r/actions/runs") == {"total_count": 1}
    assert seen == {"auth": "Bearer t", "url": "https://api.github.com/repos/o/r/actions/runs"}

    def broken(request: Any, timeout: int) -> io.BytesIO:
        raise urllib.error.URLError("down")

    monkeypatch.setattr(cfl.urllib.request, "urlopen", broken)
    with pytest.raises(cfl.ApiError, match="down"):
        cfl.http_fetch("t")("x")


def test_main_uses_the_token_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """With GH_TOKEN set, the real fetch is built."""
    monkeypatch.setenv("GH_TOKEN", "t")
    monkeypatch.setattr(cfl, "http_fetch", lambda token: api([], 0, [], {}))
    assert cfl.main(["o/r"], now=NOW) == 0
