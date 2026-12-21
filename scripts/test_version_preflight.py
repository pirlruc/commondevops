"""The preflight stops a release while nothing is public yet.

Covered here: the two forms of a source, the comparison with and without a tag,
and a release that exists already. GitHub is a stand-in for ``subprocess.run``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
import version_preflight as vp

TOML = "pyproject.toml#project.version"
JSON = "package.json#version"
TEXT = r"CHANGELOG.md|^## \[(\d+\.\d+\.\d+)\]"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Three sources with one version."""
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    (tmp_path / "package.json").write_text('{"version": "v1.2.3", "count": 1}')
    (tmp_path / "CHANGELOG.md").write_text("# Changes\n\n## [1.2.3]\n\n## [1.2.2]\n")
    return tmp_path


def check(root: Path, *sources: str, tag: str = "", repository: str = "") -> int:
    """Run the preflight."""
    return vp.main(["--root", str(root), "--sources", "\n".join(sources), "--tag", tag, "--repository", repository])


def test_sources_that_agree_pass(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A leading v and older changelog headings do not count."""
    assert check(root, TOML, JSON, TEXT) == 0
    assert check(root, TOML, tag="v1.2.3") == 0
    assert "the version is the same in 1 sources and tag v1.2.3" in capsys.readouterr().out


def test_a_difference_shows_both_values(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """With a tag, and between the sources."""
    (root / "package.json").write_text('{"version": "1.2.4"}')
    assert check(root, TOML, JSON) == 1
    assert f"{JSON} has 1.2.4, and {TOML} has 1.2.3" in capsys.readouterr().out
    assert check(root, TOML, tag="v2.0.0") == 1
    assert f"{TOML} has 1.2.3, and tag v2.0.0 has 2.0.0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("package.json#missing.key", "has no text at missing.key"),
        ("package.json#count", "has no text at count"),
        ("CHANGELOG.md|nothing (x)", "the pattern matches nothing"),
        ("CHANGELOG.md|no group", "exactly one group"),
        ("CHANGELOG.md|(", "missing ), unterminated"),
        ("gone.txt|(x)", "gone.txt does not exist"),
        ("package.json", "is not file#key or file|pattern"),
        ("", "name one source"),
    ],
)
def test_a_source_that_cannot_be_read_fails(
    root: Path, capsys: pytest.CaptureFixture[str], source: str, message: str
) -> None:
    """A pattern that matches nothing is not a pass (CI-035)."""
    assert check(root, source, tag="1.2.3") == 1
    assert message in capsys.readouterr().out


def test_one_source_without_a_tag_compares_nothing(root: Path) -> None:
    """There is nothing to compare it with."""
    assert check(root, TOML) == 1


@pytest.mark.parametrize(
    ("code", "error", "message"),
    [(0, "", "release v1.2.3 exists already"), (1, "gh: Not Found (HTTP 404)", ""), (1, "HTTP 500", "cannot read the release")],
)
def test_an_existing_release_fails(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], code: int, error: str, message: str
) -> None:
    """Only the answer not found lets the release start."""
    answer = SimpleNamespace(returncode=code, stderr=error)
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: answer)
    assert check(root, TOML, tag="v1.2.3", repository="o/r") == int(bool(message))
    assert message in capsys.readouterr().out
