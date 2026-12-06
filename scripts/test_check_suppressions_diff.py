"""Tests for suppression diff parsing, YAML loading, and test path detection."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_suppressions as sup
import pytest


def test_parse_deviations_and_thresholds() -> None:
    """Entries keep the fields the check reads. Nested YAML is ignored."""
    text = (
        "deviations:\n"
        "  - id: PY-QUAL-001\n"
        "    epic: QUAL-001\n"
        '    approved_by: "Engineering Lead"\n'
        "    review: 2026-12-10\n"
        "    key: statement_coverage\n"
        "  note: ignored\n"
    )
    entries = sup.parse_deviations(text)
    assert entries[0]["approved_by"] == "Engineering Lead"
    assert entries[0]["key"] == "statement_coverage"
    assert sup.parse_thresholds(
        "statement_coverage: 95\n  nested: 1\nname: core\n"
    ) == {"statement_coverage": 95.0}


def test_lint_window_default_file_and_skipped_git_dir(tmp_path: Path) -> None:
    """The window is 14, then the smallest declared value, ignoring .git."""
    assert sup.lint_window_days(tmp_path) == 14
    (tmp_path / "python.profile.thresholds.yml").write_text(
        "lint_exception_max_days: 21\n", encoding="utf-8"
    )
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "profile.thresholds.yml").write_text(
        "lint_exception_max_days: 1\n", encoding="utf-8"
    )
    assert sup.lint_window_days(tmp_path) == 21


def test_diff_paths_keep_file_and_skip_dev_null() -> None:
    """Added and removed lines keep their path. Deleted diffs are skipped."""
    diff = "--- a/src/a.py\n+++ b/src/a.py\n-old\n+new\n+++ /dev/null\n"
    added, removed = sup.added_and_removed(diff)
    assert added == [("src/a.py", "new")]
    assert removed == [("src/a.py", "old")]
    assert sup.changed_paths(diff) == ["src/a.py"]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("tests/test_a.py", True),
        ("pkg/test_mod.py", True),
        ("pkg/mod_test.py", True),
        ("WidgetTest.kt", True),
        ("web/app.spec.ts", True),
        ("web/app.spec.js", True),
        ("app/androidTest/Example.kt", True),
        ("src/app.py", False),
    ],
)
def test_is_test_path(path: str, expected: bool) -> None:
    """Test path detection matches repository naming conventions."""
    assert sup.is_test_path(path) is expected


def test_deleted_file_keeps_its_own_path() -> None:
    """Removals from a deleted file are not attributed to the next file."""
    diff = (
        "diff --git a/tests/test_old.py b/tests/test_old.py\n"
        "--- a/tests/test_old.py\n"
        "+++ /dev/null\n"
        "@@ -1 +0,0 @@\n"
        "-assert kept\n"
        "diff --git a/src/a.py b/src/b.py\n"
        "--- a/src/a.py\n"
        "+++ b/src/b.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new"
    )
    added, removed = sup.added_and_removed(diff)
    assert ("tests/test_old.py", "assert kept") in removed
    assert ("src/a.py", "old") in removed
    assert ("src/b.py", "new") in added
    assert ("tests/test_old.py", "old") not in removed
    assert sup.deleted_test_advisories(diff, removed) == [
        "advisory: deleted test file tests/test_old.py had 1 assertions"
    ]


def test_git_show_missing_and_read_missing(tmp_path: Path) -> None:
    """A path that is not in the ref or the tree is an empty file."""
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "t@e.com"], cwd=tmp_path, check=True
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=tmp_path, check=True)
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "-m", "init"], cwd=tmp_path, check=True, capture_output=True
    )
    assert sup.git_show("HEAD", "missing.py", tmp_path) == ""
    assert sup._read(tmp_path, "missing.py") == ""
