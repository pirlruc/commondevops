"""A submodule gitlink is a pin of the repository that ``.gitmodules`` names (CI-034)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_vendored_copies as cvc
import pytest

PIN = "a" * 40
BODY = '"""Text."""\n'


def git(root: Path, *args: str) -> None:
    """Run git in the fixture repository."""
    identity = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false")
    subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)


def repository(root: Path, url: str, commit: str = PIN, gitlink: bool = True) -> Path:
    """Return a repository with one submodule and one copy of a file of it."""
    git(root, "init", "-q")
    (root / ".gitmodules").write_text(f'[submodule "tools"]\n\tpath = vendor/tools\n\turl = {url}\n')
    (root / "scripts").mkdir()
    (root / "scripts" / "copy.py").write_text(f"# Vendored from o/tools@v2 ({commit}).\n{BODY}")
    git(root, "add", "-A")
    if gitlink:
        git(root, "update-index", "--add", "--cacheinfo", f"160000,{PIN},vendor/tools")
    git(root, "commit", "-q", "-m", "fixture")
    return root


@pytest.mark.parametrize(
    "url",
    ["https://github.com/o/tools.git", "https://github.com/o/tools", "git@github.com:o/tools.git"],
)
@pytest.mark.parametrize(
    ("source", "code", "text"),
    [(BODY, 0, "ok (1 compared, 0 listed)"), ('"""Text!"""\n', 1, "differs from scripts/copy.py at o/tools@v2")],
)
def test_a_copy_is_compared_with_the_submodule_pin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], url: str, source: str, code: int, text: str
) -> None:
    """One changed byte fails."""
    read: list[tuple[str, ...]] = []

    def fetch(*request: str) -> str:
        read.append(request)
        return source

    assert cvc.main([str(repository(tmp_path, url))], fetch) == code
    assert text in capsys.readouterr().out
    assert read == [("o/tools", "scripts/copy.py", PIN)]


def test_another_commit_than_the_gitlink_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A copy that was not refreshed with the submodule is named."""
    root = repository(tmp_path, "https://github.com/o/tools.git", commit="b" * 40)
    assert cvc.main([str(root)], lambda *_: BODY) == 1
    assert f"and the workflows and submodules pin {PIN[:12]}" in capsys.readouterr().out


@pytest.mark.parametrize(("url", "gitlink"), [("../tools", True), ("https://github.com/o/tools.git", False)])
def test_a_submodule_without_a_pin_is_listed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], url: str, gitlink: bool
) -> None:
    """A relative address names no repository, and a section without a gitlink no commit."""
    assert cvc.main([str(repository(tmp_path, url, gitlink=gitlink))], lambda *_: BODY) == 0
    assert "no workflow or submodule pins that repository" in capsys.readouterr().out


def test_submodules_that_cannot_be_read_fail(tmp_path: Path) -> None:
    """Without the pins the copies would only be listed (CI-035)."""
    (tmp_path / ".gitmodules").write_text('[submodule "tools"]\n\tpath = t\n\turl = https://github.com/o/tools\n')
    with pytest.raises(subprocess.CalledProcessError):
        cvc.main([str(tmp_path)], lambda *_: BODY)
