"""CMN-SELFPACK-001: issues-sync reads Guardrail IDs from a chosen pack root."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from issues_sync import cli
from issues_sync.deviation_check import _uninitialized_gitlink, deviation_id_errors
from issues_sync.errors import ManifestError
from issues_sync.manifest import load_manifest

DEVIATION = """deviations:
  - id: CI-032
    why: test
    epic: GR-FREE-001
    owner: me
    approved_by: me
    review: 2099-01-01
"""
MANIFEST = """milestones:
  - name: Continuous improvement
    epics:
      - id: GR-FREE-001
        status: done
        title: Free tier rulesets
"""


def pack_repo(root: Path, ids: str = "- **[CI-032]** rule\n") -> Path:
    """A repository whose pack is at the root and whose manifest is in docs/."""
    (root / "ci").mkdir()
    (root / "ci" / "guardrails.md").write_text(ids)
    (root / "docs").mkdir()
    (root / "docs" / "issues.yml").write_text(MANIFEST)
    (root / "docs" / "guardrail-deviations.yml").write_text(DEVIATION)
    return root / "docs" / "issues.yml"


def commit_gitlink(root: Path, path: str) -> None:
    """Commit an unpopulated submodule entry at ``path``."""
    identity = ["-c", "user.email=t@t", "-c", "user.name=t"]
    for args in (
        ["init", "-q"],
        ["update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},{path}"],
        [*identity, "commit", "-qm", "gitlink"],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_pack_root_option_finds_ids(tmp_path: Path) -> None:
    """The named root is read instead of docs/guardrails."""
    loaded = load_manifest(pack_repo(tmp_path), guardrails_root=tmp_path)
    assert loaded["milestones"][0]["epics"][0]["id"] == "GR-FREE-001"


def test_default_root_fails_closed(tmp_path: Path) -> None:
    """No docs/guardrails and no option is an error."""
    with pytest.raises(ManifestError, match="pinned guardrails pack not found"):
        load_manifest(pack_repo(tmp_path))


def test_unknown_id_names_the_root(tmp_path: Path) -> None:
    """The message names the id and the pack that lacks it."""
    manifest = pack_repo(tmp_path, ids="- **[CI-001]** other\n")
    errors = deviation_id_errors(manifest.parent / "guardrail-deviations.yml", tmp_path)
    assert "CI-032" in errors[0]
    assert str(tmp_path) in errors[0]


def test_cli_accepts_the_pack_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """--validate-only passes with --guardrails-root."""
    args = ["--yaml", str(pack_repo(tmp_path)), "--validate-only", "--repo", ""]
    monkeypatch.setattr(sys, "argv", ["issues-sync", *args, "--guardrails-root", str(tmp_path)])
    monkeypatch.setattr(cli, "_report_orphans_if_possible", lambda *_: None)
    cli.main()
    assert "manifest ok" in capsys.readouterr().out


def test_uninitialized_gitlink_at_custom_path(tmp_path: Path) -> None:
    """The lookup starts at the repository top, not two parents above the pack."""
    commit_gitlink(tmp_path, "vendor/pack")
    assert _uninitialized_gitlink(tmp_path / "vendor" / "pack") is True
    assert _uninitialized_gitlink(tmp_path / "missing") is False


def test_gitlink_outside_a_repository(tmp_path: Path) -> None:
    """A plain directory has no gitlink."""
    assert _uninitialized_gitlink(tmp_path / "docs" / "guardrails") is False


def test_unpopulated_gitlink_is_a_note(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An uninitialized pack prints a note and does not fail."""
    commit_gitlink(tmp_path, "vendor/pack")
    deviations = tmp_path / "guardrail-deviations.yml"
    deviations.write_text(DEVIATION)
    assert deviation_id_errors(deviations, tmp_path / "vendor" / "pack") == []
    assert "is not checked out" in capsys.readouterr().err
