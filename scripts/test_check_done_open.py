"""Tests for the comparison of done manifest items with open issues (CI-035)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import check_done_open as cdo
import pytest

MANIFEST = """
phases:
  - id: A-001
    status: done
    tasks:
      - {id: A-001-T1, status: done}
      - {id: A-001-T2, status: open}
"""


class GitHub:
    """Serve one answer per lookup, and move the clock on sleep."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *answers: list[str]) -> None:
        """Install the stand-ins for gh, the clock, and sleep."""
        self.answers = list(answers)
        self.now = 0.0
        self.lookups = 0
        monkeypatch.setattr(subprocess, "run", self.run)
        monkeypatch.setattr(cdo.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(cdo.time, "sleep", self.sleep)
        monkeypatch.setenv("GH_TOKEN", "t")
        monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")

    def sleep(self, seconds: float) -> None:
        """Advance the clock."""
        self.now += seconds

    def run(self, *_: object, **__: object) -> SimpleNamespace:
        """Return the next answer. The last one repeats."""
        self.lookups += 1
        titles = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        issues = [{"title": title} for title in titles]
        return SimpleNamespace(returncode=0, stdout=json.dumps(issues), stderr="")


@pytest.fixture
def manifest(tmp_path: Path) -> str:
    """A manifest with two done items."""
    path = tmp_path / "issues.yml"
    path.write_text(MANIFEST)
    return str(path)


def test_an_item_that_closes_during_the_wait_passes(manifest: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The sync follows the merge."""
    github = GitHub(monkeypatch, ["Task: [A-001-T1] x"], ["Task: [A-001-T1] x"], ["Task: [A-001-T2] y"])
    assert cdo.main([manifest, "--wait-minutes", "10"]) == 0
    assert github.lookups == 3


def test_an_item_that_stays_open_fails(
    manifest: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A real difference is still reported, after the time limit."""
    github = GitHub(monkeypatch, ["Epic: [A-001] x"])
    assert cdo.main([manifest, "--wait-minutes", "1"]) == 1
    assert github.now == 60
    assert "A-001" in capsys.readouterr().err


def test_no_wait_is_the_default(manifest: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """One lookup decides."""
    github = GitHub(monkeypatch, ["Epic: [A-001] x"])
    assert cdo.main([manifest]) == 1
    assert github.lookups == 1


def test_every_page_is_read(manifest: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A full page is followed by the next one."""
    GitHub(monkeypatch, ["other"] * 100, ["Epic: [A-001] x"])
    assert cdo.main([manifest]) == 1
    GitHub(monkeypatch, ["other"] * 100, [])
    assert cdo.main([manifest]) == 0


@pytest.mark.parametrize("missing", ["GH_TOKEN", "GITHUB_REPOSITORY"])
def test_a_missing_setting_skips(manifest: str, monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    """The reason is printed and the lookup does not run."""
    github = GitHub(monkeypatch, [])
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv(missing)
    assert cdo.main([manifest]) == 0
    assert cdo.main([manifest + ".typo"]) == 0
    assert github.lookups == 0


def test_a_failed_lookup_is_not_a_pass(manifest: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """An API error and an unexpected answer fail."""
    GitHub(monkeypatch, [])
    for result in (
        SimpleNamespace(returncode=1, stdout="", stderr="HTTP 500"),
        SimpleNamespace(returncode=0, stdout="{}", stderr=""),
    ):
        monkeypatch.setattr(subprocess, "run", lambda *_, _result=result, **__: _result)
        with pytest.raises(SystemExit):
            cdo.main([manifest])
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: SimpleNamespace(returncode=0, stdout="x", stderr=""))
    assert cdo.main([manifest]) == 1
