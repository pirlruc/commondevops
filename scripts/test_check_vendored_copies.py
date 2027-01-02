"""Tests for the comparison of vendored scripts with their source."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_vendored_copies as cvc
import pytest

NEW, OLD = "a" * 40, "b" * 40
SOURCE = '#!/usr/bin/env python3\n"""Text."""\n'
HEAD = "# Vendored from o/tools@v2 ({}).\n"


def caller(root: Path, *headers: str, body: str = '"""Text."""\n') -> Path:
    """A repository that pins ``o/tools`` at NEW and has one copy per header."""
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text(f"jobs:\n  a:\n    uses: o/tools/.github/workflows/x.yml@{NEW}\n")
    (root / "scripts").mkdir()
    (root / "scripts" / "own.py").write_text(SOURCE)
    for index, header in enumerate(headers):
        (root / "scripts" / f"copy{index}.py").write_text(f"#!/usr/bin/env python3\n{header}{body}")
    return root


@pytest.mark.parametrize(
    ("header", "body", "code", "text"),
    [
        (HEAD.format(NEW), '"""Text."""\n', 0, "ok (1 compared, 0 listed)"),
        (HEAD.format(OLD), '"""Text."""\n', 1, f"is o/tools@v2 ({OLD[:12]}), and the workflows pin {NEW[:12]}"),
        ("# Vendored from o/tools@v2 scripts/copy0.py\n", '"""Text."""\n', 1, "(no commit)"),
        (HEAD.format(NEW), '"""Edited."""\n', 1, "differs from scripts/copy0.py at o/tools@v2"),
        ("# Vendored from o/other@1.0.0 common/scripts/x.py\n", '"""Edited."""\n', 0, "no workflow pins that repository"),
        ("# Vendored by hand.\n", '"""Edited."""\n', 0, "ok (0 compared, 0 listed)"),
    ],
)
def test_a_copy_equals_its_source_at_the_pin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], header: str, body: str, code: int, text: str
) -> None:
    """The header line itself is not part of the comparison."""
    assert cvc.main([str(caller(tmp_path, header, body=body))], lambda *_: SOURCE) == code
    assert text in capsys.readouterr().out


def test_the_path_after_the_commit_names_the_source(tmp_path: Path) -> None:
    """A copy can have another place than its source."""
    seen: list[tuple[str, str, str]] = []

    def read(*request: str) -> str:
        seen.append((request[0], request[1], request[2]))
        return SOURCE

    header = f"# Vendored from o/tools@v2 ({NEW}) lib/x.py\n"
    assert cvc.main([str(caller(tmp_path, header))], read) == 0
    assert seen == [("o/tools", "lib/x.py", NEW)]


def test_an_unreadable_source_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Nothing was compared, so it is not a pass (CI-035)."""

    def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert command[-1] == f"repos/o/tools/contents/scripts/copy0.py?ref={NEW}"
        raise subprocess.CalledProcessError(1, command, stderr="HTTP 404\n")

    monkeypatch.setattr(cvc.subprocess, "run", run)
    assert cvc.main([str(caller(tmp_path, HEAD.format(NEW)))]) == 1
    assert "cannot be compared with scripts/copy0.py at aaaaaaaaaaaa: HTTP 404" in capsys.readouterr().out


def test_a_changed_copy_in_a_subfolder_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A package keeps its files one level down."""
    root = caller(tmp_path)
    (root / "scripts" / "pkg").mkdir()
    (root / "scripts" / "pkg" / "cli.py").write_text(f"{HEAD.format(NEW)}'''Edited.'''\n")
    assert cvc.main([str(root)], lambda *_: SOURCE) == 1
    assert "differs from scripts/pkg/cli.py at o/tools@v2" in capsys.readouterr().out


def test_each_issues_sync_copy_names_the_pinned_scaffold() -> None:
    """The header is the pin of the submodule, and no module is missing (CI-034)."""
    root = Path(__file__).resolve().parents[1]
    gitlink = subprocess.run(
        ["git", "ls-tree", "HEAD", ".github/scaffold"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split()[2]
    files = [root / "scripts" / "issues-sync.py", *(root / "scripts" / "issues_sync").glob("*.py")]
    copies = {path.name: cvc.read_copy(root, path) for path in files}
    assert {name for name, copy in copies.items() if not copy} == set()
    assert {(copy.repository, copy.commit) for copy in copies.values()} == {("pirlruc/github-scaffold", gitlink)}
