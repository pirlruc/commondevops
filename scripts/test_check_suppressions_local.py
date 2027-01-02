"""Tests for the diff of a working tree with uncommitted changes."""

from __future__ import annotations

from pathlib import Path

import check_suppressions as sup
import pytest
from script_testing import git, write_files


def _repository(root: Path) -> None:
    """Create a repository with one commit on ``main`` and a feature branch."""
    write_files(root, {"a.sh": "echo a\n"})
    git(root, "init", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    git(root, "switch", "-q", "-c", "feature-x")


@pytest.mark.parametrize("name", ["a.sh", "new.sh"])
@pytest.mark.parametrize("staged", [True, False])
def test_uncommitted_suppression_is_a_finding(
    tmp_path: Path, name: str, staged: bool
) -> None:
    """A local run before the first commit reads changed and new files."""
    _repository(tmp_path)
    marker = "# shellcheck " + "disable=SC1003\n"
    with (tmp_path / name).open("a", encoding="utf-8") as file:
        file.write(marker)
    if staged:
        git(tmp_path, "add", name)
    problems, _ = sup.evaluate(tmp_path, "main")
    assert [problem.split(":")[0] for problem in problems] == [name]


def test_other_checkouts_binaries_and_ignored_files_are_not_read(
    tmp_path: Path,
) -> None:
    """CI checks the tools out below the workspace. They are not the change."""
    _repository(tmp_path)
    marker = "# shellcheck " + "disable=SC1003\n"
    tools = tmp_path / "_tools"
    tools.mkdir()
    _repository(tools)
    (tools / "b.sh").write_text(marker, encoding="utf-8")
    (tmp_path / ".git/info/exclude").write_text("build/\n", encoding="utf-8")
    (tmp_path / "build").mkdir()
    (tmp_path / "build/c.sh").write_text(marker, encoding="utf-8")
    (tmp_path / "d.bin").write_bytes(b"\0" + marker.encode())
    assert sup.git_diff("main", tmp_path) == ""


def test_base_changes_are_not_part_of_the_diff(tmp_path: Path) -> None:
    """The diff starts where the branch left the base, not at its tip."""
    _repository(tmp_path)
    git(tmp_path, "switch", "-q", "main")
    (tmp_path / "a.sh").write_text("echo b\n", encoding="utf-8")
    git(tmp_path, "commit", "-qam", "base")
    git(tmp_path, "switch", "-q", "feature-x")
    assert sup.git_diff("main", tmp_path) == ""
