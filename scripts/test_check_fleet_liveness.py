"""A repository that starts no runs is reported from outside it (CMN-FLEETLIVE-001).

Commits in the window without a workflow run, and a merged pull request whose
head has no check suite, are the two signs of the outage that ran from
2026-10-30 to 2026-12-21. A quiet week is not an outage, and an answer that
cannot be read is never counted as live (CI-035).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import check_fleet_liveness as cfl
import pytest

NOW = datetime(2026, 12, 22, tzinfo=UTC)
SINCE = "2026-12-15T00:00:00Z"


def api(commits: list[Any], runs: int, pulls: list[Any], suites: dict[str, int]) -> cfl.Fetch:
    """Return a fake API for one repository named o/r."""
    answers = {"commits?": commits, "actions/runs?": {"total_count": runs}, "pulls?": pulls}

    def fetch(path: str) -> Any:
        assert "/commits?" not in path or f"since={SINCE}" in path
        if "/check-suites" in path:
            return {"total_count": suites[path.split("/")[4]]}
        return next(answer for key, answer in answers.items() if path.startswith(f"repos/o/r/{key}"))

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
