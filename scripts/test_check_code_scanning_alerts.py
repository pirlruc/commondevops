"""Tests for the code-scanning alert comparison (CI-067, CI-069)."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import check_code_scanning_alerts as csa
import pytest

SHA = "a" * 40
ARGS = ["--repo", "o/r", "--head-ref", "refs/pull/1/merge", "--head-sha", SHA]
ARGS += ["--base-ref", "refs/heads/main", "--since", "2026-12-01T00:00:00Z", "--delay", "0"]


def alert(number: int, category: str = "trivy", **extra: Any) -> dict[str, Any]:
    """One alert as the API returns it."""
    return {"number": number, "most_recent_instance": {"category": category}, **extra}


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, list[dict[str, Any]]]:
    """Answers by path prefix, with one valid deviation in the repository."""
    review = (dt.datetime.now(dt.UTC).date() + dt.timedelta(days=5)).isoformat()
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guardrail-deviations.yml").write_text(
        f"deviations:\n  - id: SC-001\n    why: x\n    epic: E-1\n    owner: o\n"
        f"    approved_by: Engineering Lead\n    review: {review}\n"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PR_BODY", raising=False)
    answers: dict[str, list[dict[str, Any]]] = {
        "analyses": [{"category": "trivy", "commit_sha": SHA}],
        "alerts?state=open&ref=refs/pull": [alert(1)],
        "alerts?state=open&ref=refs/heads": [alert(1)],
        "alerts?state=dismissed": [],
    }

    def fake(_repo: str, path: str) -> list[dict[str, Any]]:
        return next(value for key, value in answers.items() if path.startswith(key))

    monkeypatch.setattr(csa, "fetch", fake)
    return answers


def test_an_unchanged_count_passes(api: dict[str, list[dict[str, Any]]]) -> None:
    """The same alerts on both refs pass, and so does a lower count."""
    assert csa.main(ARGS) == 0
    api["alerts?state=open&ref=refs/pull"] = []
    assert csa.main(ARGS) == 0


def test_a_rise_in_one_category_fails(
    api: dict[str, list[dict[str, Any]]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A fall in another category does not offset it. A valid citation does."""
    api["alerts?state=open&ref=refs/heads"] = [alert(1), alert(2, "zizmor")]
    api["alerts?state=open&ref=refs/pull"] = [alert(1), alert(3)]
    assert csa.main(ARGS) == 1
    assert "trivy: 1 open alerts on the base, 2 here (#3)" in capsys.readouterr().err
    monkeypatch.setenv("PR_BODY", "deviation: SC-999")
    assert csa.main(ARGS) == 1
    monkeypatch.setenv("PR_BODY", "Accepted. deviation: SC-001")
    assert csa.main(ARGS) == 0


def test_a_dismissal_needs_a_deviation(
    api: dict[str, list[dict[str, Any]]], capsys: pytest.CaptureFixture[str]
) -> None:
    """Only a dismissal after the pull request was opened counts."""
    late = "2026-12-02T00:00:00Z"
    api["alerts?state=dismissed"] = [alert(4, dismissed_at="2026-11-01T00:00:00Z")]
    assert csa.main(ARGS) == 0
    api["alerts?state=dismissed"] = [alert(5, dismissed_at=late, dismissed_comment="noise")]
    assert csa.main(ARGS) == 1
    assert "alert #5 was dismissed: cites no deviation" in capsys.readouterr().err
    cited = alert(5, dismissed_at=late, dismissed_comment="deviation: SC-001")
    api["alerts?state=dismissed"] = [cited]
    assert csa.main(ARGS) == 0


def test_no_analysis_of_the_head_commit_fails(
    api: dict[str, list[dict[str, Any]]], capsys: pytest.CaptureFixture[str]
) -> None:
    """An older analysis of the same ref does not count."""
    api["analyses"] = [{"category": "trivy", "commit_sha": "b" * 40}]
    assert csa.main([*ARGS, "--attempts", "3"]) == 1
    assert "nothing was compared" in capsys.readouterr().err


def test_waits_until_two_reads_agree(monkeypatch: pytest.MonkeyPatch) -> None:
    """A category that arrives late is still compared."""
    reads = iter([["a"], ["a", "b"], ["a", "b"]])
    monkeypatch.setattr(
        csa, "fetch", lambda *_: [{"category": c, "commit_sha": SHA} for c in next(reads)]
    )
    assert csa.wait_for_analyses("o/r", "ref", SHA, 5, 0) == {"a", "b"}


def test_fetch_joins_the_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """gh --slurp returns a list of pages."""
    seen: list[list[str]] = []

    def output(command: list[str], **_: object) -> str:
        seen.append(command)
        return json.dumps([[{"number": 1}], [{"number": 2}]])

    monkeypatch.setattr(csa.subprocess, "check_output", output)
    assert [item["number"] for item in csa.fetch("o/r", "alerts?state=open")] == [1, 2]
    assert seen[0][-1] == "repos/o/r/code-scanning/alerts?state=open&per_page=100"
