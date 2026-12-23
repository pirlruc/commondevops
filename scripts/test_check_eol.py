"""The end-of-life watch names each version that needs work, and fails when it cannot know."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import check_eol
import pytest
from tracking_issues import Reminder

TODAY = dt.date(2026, 12, 23)
TABLE = [
    {"cycle": "3.13", "eol": "2029-10-31"},
    {"cycle": "3.12", "eol": "2027-03-23"},
    {"cycle": "3.1", "eol": "2012-04-09"},
    {"cycle": "9", "eol": True},
    {"cycle": "10", "eol": False},
    {"cycle": "11", "eol": "soon"},
]


@pytest.fixture(name="synced")
def fixture_synced(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    """Answer with the table, and keep what would go to GitHub."""
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(check_eol, "sync", lambda *given: calls.append(given))
    monkeypatch.setattr(check_eol, "fetch", lambda product: TABLE)
    return calls


def watch(folder: Path, text: str, *options: str) -> int:
    """Run the watch on a file with this text."""
    (folder / "versions").write_text(text)
    files = ["--product", "tool", "--versions-file", str(folder / "versions"), "--repository", "o/r"]
    return check_eol.main([*files, *options], TODAY)


def wanted(synced: list[tuple[Any, ...]]) -> list[Reminder]:
    """Return the reminders of the only sync."""
    [(repository, items, head, _, _)] = synced
    assert repository == "o/r"
    assert all(item.marker.startswith(head) and item.body.startswith(item.marker) for item in items)
    return list(items)


def test_a_supported_version_has_no_issue(tmp_path: Path, synced: list[tuple[Any, ...]]) -> None:
    """The sync still runs, so an old issue closes."""
    assert watch(tmp_path, "# in use\n3.13.4  # default\n10\n") == 0
    assert wanted(synced) == []


def test_soon_and_past_are_two_states(tmp_path: Path, synced: list[tuple[Any, ...]]) -> None:
    """90 days before the date is inside the limit, and 3.12 is not read as 3.1."""
    assert watch(tmp_path, "3.12\n3.12.1\n3.1\n9\n") == 0
    source = tmp_path / "versions"
    assert [(item.title, item.marker) for item in wanted(synced)] == [
        ("tool 3.12 reaches its end of life on 2027-03-23", f"<!-- eol-watch:tool:{source}:3.12:soon -->"),
        ("tool 3.1 reached its end of life on 2012-04-09", f"<!-- eol-watch:tool:{source}:3.1:past -->"),
        ("tool 9 reached its end of life", f"<!-- eol-watch:tool:{source}:9:past -->"),
    ]


def test_the_log_names_each_line(tmp_path: Path, synced: list[tuple[Any, ...]], capsys: pytest.CaptureFixture[str]) -> None:
    """Also the ones without a date."""
    assert watch(tmp_path, "3.13\n9\n10\n") == 0
    assert capsys.readouterr().out.splitlines()[:3] == [
        "tool 3.13: end of life 2029-10-31",
        "tool 9: end of life has passed, without a date",
        "tool 10: end of life not planned",
    ]


def test_the_limit_is_an_input(tmp_path: Path, synced: list[tuple[Any, ...]]) -> None:
    """One day less, and the version is not named."""
    assert watch(tmp_path, "3.12\n", "--warn-days", "89") == 0
    assert wanted(synced) == []


def test_a_pattern_reads_the_versions_from_a_dockerfile(tmp_path: Path, synced: list[tuple[Any, ...]]) -> None:
    """The file that sets the version is the source."""
    assert watch(tmp_path, "FROM x/tool:3.1-slim\nFROM x/tool:3.13\n", "--versions-pattern", r"^FROM x/tool:([0-9.]+)") == 0
    assert [item.title for item in wanted(synced)] == ["tool 3.1 reached its end of life on 2012-04-09"]


@pytest.mark.parametrize(
    ("text", "options", "message"),
    [
        ("4.0\n5\n3.13\n", (), "does not know version 4.0; endoflife.date does not know version 5"),
        ("# nothing\n", (), "names no version"),
        ("3.13\n", ("--versions-pattern", "tool:(.*)"), "names no version"),
        ("3.13\n", ("--versions-pattern", "3"), "needs one group"),
        ("3.13\n", ("--versions-pattern", "("), "unterminated"),
        ("11\n", (), "'soon', which is not a date"),
    ],
)
def test_no_answer_fails_and_changes_no_issue(
    tmp_path: Path, synced: list[tuple[Any, ...]], capsys: pytest.CaptureFixture[str], text: str, options: tuple[str, ...], message: str
) -> None:
    """A watch that knows nothing is not a pass (CI-035)."""
    assert watch(tmp_path, text, *options) == 1
    assert message in capsys.readouterr().out
    assert synced == []


def test_another_answer_than_a_table_fails(tmp_path: Path, synced: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch) -> None:
    """The service can change its format."""
    monkeypatch.setattr(check_eol, "fetch", lambda product: {"result": []})
    assert watch(tmp_path, "3.13\n") == 1
    assert synced == []
