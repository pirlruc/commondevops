"""Tests for the scanner ignore horizon."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from types import SimpleNamespace

import check_ignore_horizon as horizon
import pytest

TODAY = dt.date(2026, 12, 5)
LIMIT = 30


def test_horizon_days_and_trivy_window() -> None:
    """Past, far, and unscoped entries fail. A dated path entry passes."""
    assert horizon.horizon_days("vuln_ignore_max_days: 30\n") == 30
    past = """
vulnerabilities:
  - id: CVE-1
    paths:
      - "**/bin"
    expired_at: 2026-12-01
"""
    assert any(
        "expired" in item for item in horizon.check_trivy(Path("a"), past, TODAY, LIMIT)
    )
    far = past.replace("2026-12-01", "2027-02-23")
    assert any(
        "past 30" in item for item in horizon.check_trivy(Path("a"), far, TODAY, LIMIT)
    )
    bare = """
vulnerabilities:
  - id: CVE-2
    expired_at: 2027-01-04
    statement: metadata only
"""
    assert any(
        "no path" in item for item in horizon.check_trivy(Path("a"), bare, TODAY, LIMIT)
    )
    cited = bare.replace("metadata only", "metadata only. deviation: DOCKER-SEC-001.")
    assert horizon.check_trivy(Path("a"), cited, TODAY, LIMIT) == []
    missing = """
vulnerabilities:
  - id: CVE-3
    paths:
      - "**/bin"
"""
    assert any(
        "no expired_at" in item
        for item in horizon.check_trivy(Path("a"), missing, TODAY, LIMIT)
    )


def test_citation_belongs_to_one_entry() -> None:
    """A citation in another entry does not cover an entry without a path."""
    text = (
        "vulnerabilities:\n"
        "- id: CVE-1 # deviation: DOCKER-SEC-001\n"
        "  expired_at: 2027-01-04\n"
        "- id: CVE-2\n"
        "  expired_at: 2027-01-04 # reviewed\n"
        "  # deviation: DOCKER-SEC-001\n"
    )
    assert horizon.check_trivy(Path("a"), text, TODAY, LIMIT) == [
        "a: CVE-2 has no path and cites no deviation"
    ]


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("CVE-1", "no exp: date"),
        ("CVE-1 exp:2026-01-01 # deviation: DOCKER-SEC-001", "expired on"),
        ("CVE-1 exp:2027-06-01 # deviation: DOCKER-SEC-001", "past 30 days"),
        ("CVE-1 exp:2027-01-04", "cites no deviation"),
    ],
)
def test_plain_ignore_file(tmp_path: Path, line: str, message: str) -> None:
    """Each line of a plain .trivyignore has a date and a deviation."""
    path = tmp_path / ".trivyignore"
    path.write_text(f"# note\n\n{line}\n")
    found = horizon.check_tree(tmp_path, TODAY, LIMIT)
    assert len(found) == 1
    assert message in found[0]
    path.write_text("CVE-1 exp:2027-01-04 # deviation: DOCKER-SEC-001\n")
    assert horizon.check_tree(tmp_path, TODAY, LIMIT) == []


def test_grype_review_and_tree(tmp_path: Path) -> None:
    """A grype review outside the window fails, and the tree walk reports it.

    Args:
        tmp_path (Path): Pytest temporary directory.
    """
    assert horizon.check_grype(
        Path("g"), "ignore:\n  - vulnerability: X\n", TODAY, LIMIT
    )
    late = "# Review: 2027-06-01\nignore:\n"
    assert any(
        "past 30" in item for item in horizon.check_grype(Path("g"), late, TODAY, LIMIT)
    )
    past = "# Review: 2026-01-01\nignore:\n"
    assert any(
        "expired" in item for item in horizon.check_grype(Path("g"), past, TODAY, LIMIT)
    )
    ok = tmp_path / ".grype.yaml"
    ok.write_text("# Review: 2027-01-04\nignore:\n", encoding="utf-8")
    trivy = tmp_path / "docker"
    trivy.mkdir()
    (trivy / ".trivyignore.yaml").write_text(
        "vulnerabilities:\n  - id: CVE-9\n    paths:\n      - bin\n    expired_at: 2027-01-04\n",
        encoding="utf-8",
    )
    assert horizon.check_tree(tmp_path, TODAY, LIMIT) == []
    with pytest.raises(ValueError, match="vuln_ignore_max_days"):
        horizon.horizon_days("other: 1\n")


def test_main_uses_an_explicit_horizon_without_the_pack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CI can pass the pinned day count when the pack checkout is private.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    review = dt.date.today() + dt.timedelta(days=7)
    (tmp_path / ".grype.yaml").write_text(
        f"# Review: {review.isoformat()}\nignore:\n", encoding="utf-8"
    )
    monkeypatch.setenv("VULN_IGNORE_MAX_DAYS", "30")
    assert horizon.main(["check", str(tmp_path)]) == 0


def test_main_reports_the_repository_and_a_bad_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """main reads the pinned threshold and fails a tree that is past it.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    monkeypatch.delenv("VULN_IGNORE_MAX_DAYS", raising=False)
    gate = tmp_path / "docs/guardrails/docker"
    gate.mkdir(parents=True)
    (gate / "profile.thresholds.yml").write_text(
        "vuln_ignore_max_days: 30\n", encoding="utf-8"
    )
    review = dt.date.today() + dt.timedelta(days=7)
    (tmp_path / ".grype.yaml").write_text(
        f"# Review: {review.isoformat()}\nignore:\n", encoding="utf-8"
    )
    trivy_dir = tmp_path / "docker/ci-lint"
    trivy_dir.mkdir(parents=True)
    (trivy_dir / ".trivyignore.yaml").write_text(
        "vulnerabilities:\n"
        "  - id: CVE-2026-0001\n"
        "    paths:\n"
        '      - "**/bin"\n'
        f"    expired_at: {review.isoformat()}\n",
        encoding="utf-8",
    )
    assert horizon.main(["check", str(tmp_path)]) == 0
    (tmp_path / ".grype.yaml").write_text(
        "# Review: 2020-01-01\nignore:\n", encoding="utf-8"
    )
    assert horizon.main(["check", str(tmp_path)]) == 1


def test_an_empty_grype_list_needs_no_date() -> None:
    """Nothing is ignored."""
    assert horizon.check_grype(Path("g"), "ignore: []\n", TODAY, LIMIT) == []
    assert horizon.check_grype(Path("g"), "ignore: [{vulnerability: X}]\n", TODAY, LIMIT)


def test_only_the_two_submodules_are_skipped(tmp_path: Path) -> None:
    """A repository or a folder named like a submodule was skipped as a whole."""
    root = tmp_path / "guardrails"
    for folder in ("docker/scaffold", "docs/guardrails/x", ".github/scaffold/x"):
        path = root / folder / ".trivyignore"
        path.parent.mkdir(parents=True)
        path.write_text("CVE-1\n")
    assert {line.split(":")[0] for line in horizon.check_tree(root, TODAY, LIMIT)} == {
        str(root / "docker/scaffold/.trivyignore")
    }


def test_an_unreadable_date_names_the_file(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """A day that does not exist is a finding of its file, not a traceback."""
    monkeypatch.setenv("VULN_IGNORE_MAX_DAYS", "30")
    (tmp_path / ".grype.yaml").write_text("# Review: 2027-02-30\nignore:\n")
    assert horizon.main(["check", str(tmp_path)]) == 1
    assert f"{tmp_path / '.grype.yaml'}: day is out of range" in capsys.readouterr().err


def test_today_is_the_utc_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A run on a developer machine gives the answer of the runner."""

    class Local(dt.date):
        @classmethod
        def today(cls) -> Local:
            return cls(2000, 1, 1)

    class Utc(dt.datetime):
        @classmethod
        def now(cls, tz: dt.tzinfo | None = None) -> Utc:
            return cls(2000, 1, 2, tzinfo=tz)

    seen: list[dt.date] = []
    monkeypatch.setattr(horizon, "dt", SimpleNamespace(date=Local, datetime=Utc, UTC=dt.UTC))
    monkeypatch.setattr(horizon, "check_tree", lambda root, today, limit: seen.append(today) or [])
    monkeypatch.setenv("VULN_IGNORE_MAX_DAYS", "30")
    assert horizon.main(["check", str(tmp_path)]) == 0
    assert seen == [dt.date(2000, 1, 2)]
