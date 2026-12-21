"""A canary fails when a target drops to zero, and names it."""

from __future__ import annotations

import json
from pathlib import Path

import check_count_floor as cf
import pytest


def check(tmp_path: Path, content: object) -> int:
    """Write the counts and judge them."""
    path = tmp_path / "counts.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content))
    return cf.main([str(path)])


def test_counts_at_the_floor_pass(tmp_path: Path) -> None:
    """A target can say that it is empty."""
    assert check(tmp_path, {"news": {"count": 5, "floor": 5}, "old": {"count": 0, "expect_empty": True}}) == 0


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ({"count": 0, "floor": 1}, "news has 0, below its floor of 1"),
        ({"count": 3, "expect_empty": True}, "news was expected to be empty and has 3"),
        ({"count": 3}, "news needs a floor"),
        ({"count": 3, "floor": 0}, "news needs a floor"),
        ({"count": True, "floor": 1}, "news has no count"),
        ({"floor": 1}, "news has no count"),
        (7, "news has no count"),
    ],
)
def test_a_bad_target_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str], entry: object, message: str) -> None:
    """The other target does not hide it."""
    assert check(tmp_path, {"ok": {"count": 1, "floor": 1}, "news": entry}) == 1
    out = capsys.readouterr().out
    assert message in out
    assert "2 targets, 1 failed" in out


@pytest.mark.parametrize(("content", "message"), [("{", "is not JSON"), ({}, "names no target"), ([], "names no target")])
def test_a_file_without_targets_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], content: object, message: str) -> None:
    """No target is not a pass (CI-035)."""
    assert check(tmp_path, content) == 1
    assert message in capsys.readouterr().out


def test_a_missing_file_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The command ended with 0 and wrote nothing."""
    assert cf.main([str(tmp_path / "gone.json")]) == 1
    assert "did not write" in capsys.readouterr().out
