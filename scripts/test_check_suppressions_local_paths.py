"""Tests for the headers and paths of a working-tree diff (CMN-SUPPLOCAL-001)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_suppressions as sup
import pytest
from test_check_suppressions_local import _repository


def test_new_files_after_a_changed_file_keep_their_own_paths(tmp_path: Path) -> None:
    """Each new file has its own header, so the hunk before it does not take its lines."""
    _repository(tmp_path)
    marker = "# shellcheck " + "disable=SC1003\n"
    (tmp_path / "a.sh").write_text("echo b\n", encoding="utf-8")
    names = ["new one.sh", "new-two.sh"]
    for name in names:
        (tmp_path / name).write_text("echo c\n" + marker, encoding="utf-8")
    problems, _ = sup.evaluate(tmp_path, "main")
    assert sorted(problem.split(":")[0] for problem in problems) == names
    assert sup.changed_paths(sup.git_diff("main", tmp_path)) == ["a.sh", *names]


@pytest.mark.parametrize("option", ["diff.mnemonicPrefix", "diff.noprefix"])
def test_the_diff_settings_of_the_user_do_not_change_the_paths(tmp_path: Path, option: str) -> None:
    """Git writes other prefixes for a working tree when the user asks for them."""
    _repository(tmp_path)
    subprocess.run(["git", "config", option, "true"], cwd=tmp_path, check=True)
    (tmp_path / "a.sh").write_text("echo b\n", encoding="utf-8")
    assert sup.changed_paths(sup.git_diff("main", tmp_path)) == ["a.sh"]


def test_a_new_symbolic_link_is_not_followed(tmp_path: Path) -> None:
    """Git stores the target of a link. The file behind it is not part of the change."""
    root = tmp_path / "repo"
    root.mkdir()
    _repository(root)
    outside = tmp_path / "outside.sh"
    outside.write_text("# shellcheck " + "disable=SC1003\n", encoding="utf-8")
    (root / "link.sh").symlink_to(outside)
    assert sup.git_diff("main", root) == ""
