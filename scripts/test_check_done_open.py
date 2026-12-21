"""The comparison of done manifest items waits for the issue sync (CI-035).

A merge starts the check on main at once, and the sync closes the issues a
little later. The clock and the pause are replaced, so no test waits.
"""

from __future__ import annotations

from pathlib import Path

import check_done_open as cdo
import pytest
from issue_server import MANIFEST, GitHub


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
