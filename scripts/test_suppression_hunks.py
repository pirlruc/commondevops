"""A hunk line is content, and a deviation entry with a comment is an entry (CI-067)."""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

import check_suppressions as sup
import pytest


def repository(root: Path, files: dict[str, str]) -> str:
    """Return the report of the added lines of a real diff that creates ``files``."""

    def git(*args: str) -> None:
        identity = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false")
        subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "base")
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "change")
    return sup.git_diff("HEAD~1", root)


def labelled(diff: str) -> set[str]:
    """Return the paths of the added lines that carry a suppression."""
    added, _ = sup.added_and_removed(diff)
    return {path for path, line in added if sup.marker_labels(path, line)}


@pytest.mark.parametrize("name", ["t.cpp", "ç.cpp", "sp ace.cpp", 'qu"ote.cpp'])
def test_a_marker_is_found_under_every_name(tmp_path: Path, name: str) -> None:
    """A hunk line that starts with '++ ' is not a header, and git quotes some names."""
    diff = repository(tmp_path, {name: "++ n;\nTEST(A, B) { GTEST_SKIP(); }\n"})
    assert labelled(diff) == {name}
    assert sup.changed_paths(diff) == [name]


def test_a_removed_comment_line_is_not_a_header() -> None:
    """A deleted '-- comment' line keeps the path of the lines after it."""
    diff = (
        "diff --git a/q.sql b/q.sql\n--- a/q.sql\n+++ b/q.sql\n"
        "@@ -1,2 +1,2 @@\n--- old comment\n-select 1;\n+++ b/other.py\n+select 2;\n"
    )
    added, removed = sup.added_and_removed(diff)
    assert removed == [("q.sql", "-- old comment"), ("q.sql", "select 1;")]
    assert added == [("q.sql", "++ b/other.py"), ("q.sql", "select 2;")]
    assert sup.changed_paths(diff) == ["q.sql"]
    assert sup.deleted_paths(diff) == []


def test_a_form_feed_does_not_end_an_added_line() -> None:
    """Text after a form feed belongs to the same line of the diff."""
    diff = "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -0,0 +1 @@\n+x = 1\x0cy = 2\n"
    assert sup.added_and_removed(diff)[0] == [("a.py", "x = 1\x0cy = 2")]


def test_a_deleted_file_with_a_quoted_name(tmp_path: Path) -> None:
    """The name of a deleted file is unquoted too."""
    diff = 'diff --git "a/q\\"x.py" "b/q\\"x.py"\n--- "a/q\\"x.py"\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n'
    assert sup.deleted_paths(diff) == ['q"x.py']


def test_an_inline_comment_keeps_each_entry_apart() -> None:
    """The second entry is read and does not write into the first one."""
    text = (
        "deviations:\n"
        "  - id: A-001\n"
        "    review: 2027-03-31  # when this entry is re-examined\n"
        '    epic: "COV-001" # x\n'
        "    approved_by: 'Lead # 1'\n"
        "  - id: B-002 # note\n"
        "    review: 2026-01-01\n"
    )
    assert sup.parse_deviations(text) == [
        {"id": "A-001", "review": "2027-03-31", "epic": "COV-001", "approved_by": "Lead # 1"},
        {"id": "B-002", "review": "2026-01-01"},
    ]
    assert dt.date.fromisoformat(sup.parse_deviations(text)[0]["review"])


def test_an_item_without_a_leading_id_writes_nowhere() -> None:
    """A dropped item never changes the entry above it. A nested list keeps its entry."""
    text = (
        "deviations:\n"
        "  - id: A-001\n"
        "    paths:\n"
        "      - a.py\n"
        "    review: 2027-03-31\n"
        "  - key: module\n"
        "    review: 2020-01-01\n"
    )
    assert sup.parse_deviations(text) == [{"id": "A-001", "review": "2027-03-31"}]


@pytest.mark.parametrize("name", ["a/x.sh", "b/x.sh"])
def test_a_removed_line_keeps_a_folder_that_looks_like_a_prefix(name: str) -> None:
    """Git writes one prefix on each header, so only that one is taken off."""
    diff = f"diff --git a/{name} b/{name}\n--- a/{name}\n+++ /dev/null\n@@ -1 +0,0 @@\n-echo\n"
    assert sup.added_and_removed(diff) == ([], [(name, "echo")])
    assert sup.deleted_paths(diff) == [name]
