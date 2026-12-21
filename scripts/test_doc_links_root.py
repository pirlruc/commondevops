"""Tests for repository root discovery and skip filters."""

from __future__ import annotations

import subprocess
from pathlib import Path

import doc_links_root as roots
import pytest


def test_resolve_root_cli_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CLI ``--root`` and ``CONSUMING_REPO_ROOT`` take precedence."""
    assert roots.resolve_root(tmp_path) == tmp_path.resolve()
    monkeypatch.setenv("CONSUMING_REPO_ROOT", str(tmp_path))
    assert roots.resolve_root(None) == tmp_path.resolve()


def test_walk_repo_root_skips_submodule_and_filters_files(tmp_path: Path) -> None:
    """Submodule pointers, vendor trees, and external paths are skipped."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "README.md").write_text("# hi\n", encoding="utf-8")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / ".git").write_text("gitdir: ../.git/modules/sub\n", encoding="utf-8")
    (sub / "README.md").write_text("# sub\n", encoding="utf-8")
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "v.md").write_text("x\n", encoding="utf-8")
    assert roots.is_submodule_git(sub / ".git")
    assert not roots.is_submodule_git(tmp_path / ".git")
    assert roots.walk_repo_root(sub) == tmp_path.resolve()
    assert roots.is_skipped(tmp_path.parent / "outside.md", tmp_path)
    assert roots.collect_doc_files(tmp_path) == [tmp_path / "README.md"]


def test_git_toplevel_and_fallbacks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """git_toplevel handles real repos, non-repos, and OSError cleanly."""
    monkeypatch.delenv("CONSUMING_REPO_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    assert roots.git_toplevel(tmp_path) is None
    assert roots.resolve_root(None) == tmp_path.resolve()
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    assert roots.git_toplevel(tmp_path) == tmp_path.resolve()

    def _raise(*_args: object, **_kwargs: object) -> object:
        """Raise OSError to simulate missing git or unreadable files."""
        raise OSError("boom")

    monkeypatch.setattr(roots.subprocess, "run", _raise)
    assert roots.git_toplevel(tmp_path) is None
    bad_git = tmp_path / "bad"
    bad_git.write_text("x", encoding="utf-8")
    monkeypatch.setattr(Path, "read_text", _raise)
    assert not roots.is_submodule_git(bad_git)


def test_skips_installed_trees_under_any_name(tmp_path: Path) -> None:
    """A virtual environment is found by its marker file, not by its name."""
    kept = tmp_path / "build" / "README.md"
    installed = [
        tmp_path / ".venv" / "a.md",
        tmp_path / "_commondevops" / "a.md",
        tmp_path / "quality-env" / "lib" / "a.md",
    ]
    for path in (kept, *installed):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    (tmp_path / "quality-env" / "pyvenv.cfg").write_text("")
    assert roots.collect_doc_files(tmp_path) == [kept]
