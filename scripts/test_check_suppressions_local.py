"""Tests for the diff of a working tree with uncommitted changes."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_suppressions as sup
import pytest


def _repository(root: Path) -> None:
    """Create a repository with one commit on ``main`` and a feature branch."""
    (root / "a.sh").write_text("echo a\n", encoding="utf-8")
    for command in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "t@e.com"],
        ["config", "user.name", "T"],
        ["add", "."],
        ["commit", "-q", "-m", "init"],
        ["switch", "-q", "-c", "feature-x"],
    ):
        subprocess.run(["git", *command], cwd=root, check=True)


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
        subprocess.run(["git", "add", name], cwd=tmp_path, check=True)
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
    subprocess.run(["git", "switch", "-q", "main"], cwd=tmp_path, check=True)
    (tmp_path / "a.sh").write_text("echo b\n", encoding="utf-8")
    subprocess.run(["git", "commit", "-qam", "base"], cwd=tmp_path, check=True)
    subprocess.run(["git", "switch", "-q", "feature-x"], cwd=tmp_path, check=True)
    assert sup.git_diff("main", tmp_path) == ""
