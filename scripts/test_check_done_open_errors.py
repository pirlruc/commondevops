"""A lookup of open issues that cannot run is named, and one that fails is an error.

A missing token or repository name is normal outside CI and prints a note. An
answer that is not a list of issues must never count as "nothing is open".
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import check_done_open as cdo
import pytest
from issue_server import MANIFEST, GitHub


@pytest.fixture
def manifest(tmp_path: Path) -> str:
    """A manifest with two done items."""
    path = tmp_path / "issues.yml"
    path.write_text(MANIFEST)
    return str(path)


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
