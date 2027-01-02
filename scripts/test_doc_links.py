"""The link checker: what it reads, what it skips, and which root it uses (DOC-LINT-001).

Copied from github-scaffold 1.25.4 tests/test_doc_links.py. The fixture table is
in test_doc_links_fixtures.py.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from doc_links import root as roots
from doc_links.dest import read_inline_destination
from doc_links.parse import iter_destinations
from doc_links.scan import collect_doc_files, is_skipped
from doc_links.title import strip_title
from test_doc_links_fixtures import lint


def write(path: Path, text: str = "x\n") -> Path:
    """Write a file and its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_good_links_pass(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "b(1).md")
    write(tmp_path / "dir" / "README.md")
    write(
        tmp_path / "docs" / "a.md",
        '[p](b(1).md) [t](../dir "Title") [a](<b(1).md>) [r](b(1).md#x)\n'
        "[w](https://example.com) [e]() [q](?x)\n[ref]: ../dir/README.md\n"
        "```\n[x](gone.md)\n~~~\n```\n",
    )
    write(tmp_path / "README.md", "[r](docs/b(1).md#x)\n")
    assert lint(["--root", str(tmp_path)]) == 0


def test_bad_links_fail_with_a_reason(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "empty").mkdir()
    links = ("gone.md", "./gone.md", "empty", "../../up.md", "/etc/x", "C:/x", "\\\\x")
    write(tmp_path / "a.md", "\n".join(f"[x]({link})" for link in links))
    assert lint(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert out.count("a.md ->") == len(links)
    assert out.count("absolute path") == 3
    assert "directory target" in out and "escapes repository root" in out


def test_no_documents_is_an_error(tmp_path: Path) -> None:
    assert lint(["--root", str(tmp_path)]) == 1


def test_nested_checkouts_and_installed_trees_are_skipped(tmp_path: Path) -> None:
    for name in ("a.md", "rules/b.mdc", ".venv/c.md", "sub/.git", "sub/deep/d.md"):
        write(tmp_path / name)
    assert [path.name for path in collect_doc_files(tmp_path)] == ["a.md", "b.mdc"]
    assert is_skipped(tmp_path.parent / "x.md", tmp_path)


def test_a_virtual_environment_under_any_name_is_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path / "README.md", "[ok](docs/a.md)\n")
    write(tmp_path / "docs" / "a.md")
    write(tmp_path / ".ci-venv" / "pyvenv.cfg")
    write(tmp_path / ".ci-venv" / "lib" / "pkg" / "README.md", "[x](gone.md)\n")
    write(tmp_path / "envname" / "pyvenv.cfg")
    write(tmp_path / "envname" / "lib" / "README.md", "[x](gone.md)\n")
    assert lint(["--root", str(tmp_path)]) == 0
    write(tmp_path / "docs" / "b.md", "[x](gone.md)\n")
    assert lint(["--root", str(tmp_path)]) == 1
    assert "b.md -> gone.md" in capsys.readouterr().out


def test_unfinished_destinations() -> None:
    for text in ("](", "](  ", "](<a", "](a"):
        assert iter_destinations(text) == []
    assert read_inline_destination("<a>", 0) == ("a", 3)


def test_titles() -> None:
    cases = {"": "", "<a b>": "a b", "<a": "<a", "a 'T'": "a", "a b": "a"}
    assert {raw: strip_title(raw) for raw in cases} == cases


def test_root_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONSUMING_REPO_ROOT", str(tmp_path / "env"))
    assert roots.resolve_root(tmp_path) == tmp_path
    assert roots.resolve_root(None) == tmp_path / "env"
    monkeypatch.delenv("CONSUMING_REPO_ROOT")
    work = tmp_path / "repo" / "sub"
    work.mkdir(parents=True)
    monkeypatch.chdir(work)
    assert roots.resolve_root(None) == work
    subprocess.run(["git", "init", "-q", str(tmp_path / "repo")], check=True)
    assert roots.resolve_root(None) == tmp_path / "repo"


def test_walk_passes_a_submodule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".git").mkdir()
    write(tmp_path / "README.md")
    write(tmp_path / "sub" / "README.md")
    pointer = write(tmp_path / "sub" / ".git", "gitdir: ../.git/modules/sub\n")
    assert roots.walk_repo_root(tmp_path / "sub") == tmp_path

    def refuse(*_args: object, **_kwargs: object) -> str:
        raise OSError

    monkeypatch.setattr(Path, "read_text", refuse)
    assert roots.is_submodule_git(pointer) is False
    monkeypatch.setattr(subprocess, "run", refuse)
    assert roots.git_toplevel(tmp_path) is None
