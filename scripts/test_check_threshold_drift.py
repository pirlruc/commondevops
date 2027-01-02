"""Tests for the vendored threshold comparison."""

from __future__ import annotations

from pathlib import Path

import check_threshold_drift as drift
import pytest

PACK = 'a_max: 5  # X-001\ndeny_list: ["B", "A"]\nother: 1\n'


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with one pinned pack named shell."""
    pack = tmp_path / "docs" / "guardrails" / "shell"
    pack.mkdir(parents=True)
    (pack / "profile.thresholds.yml").write_text(PACK)
    (tmp_path / "scripts").mkdir()
    return tmp_path


def vendor(repo: Path, text: str, pack: str = "shell") -> None:
    """Write one vendored profile."""
    (repo / "scripts" / f"{pack}.profile.thresholds.yml").write_text(text)


def test_match_ignores_comments_and_list_style(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A block list equals the same flow list. A key only in the pack is fine."""
    vendor(repo, 'a_max: 5\ndeny_list:\n  - "B"\n  - "A"  # why\n')
    assert drift.main([str(repo)]) == 0
    assert "2 vendored thresholds match" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("a_max: 6\n", "a_max is ['6']"),
        ('a_max: 5\ndeny_list: ["B"]\n', "deny_list is ['B']"),
        ("a_max: 5\nretired: 1\n", "retired is not in the pinned pack"),
        ("", "no threshold was compared"),
    ],
)
def test_drift_fails(
    repo: Path, text: str, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A changed number, a shorter list, an unknown key, and an empty run fail."""
    vendor(repo, text)
    assert drift.main([str(repo)]) == 1
    assert message in capsys.readouterr().err


def test_extra_keys_and_missing_pack(repo: Path) -> None:
    """A named extra key passes. A profile without a pack fails."""
    vendor(repo, "a_max: 5\nmine: 1\n")
    assert drift.main([str(repo), "--extra", "mine theirs"]) == 0
    vendor(repo, "x: 1\n", pack="absent")
    assert drift.main([str(repo), "--extra", "mine"]) == 1


def test_an_extra_key_that_the_pack_defines_is_compared(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An extra name must not hide a key that the pack filled later."""
    vendor(repo, 'a_max: 6\nmine: 1\n')
    assert drift.main([str(repo), "--extra", "a_max mine"]) == 1
    assert "a_max is ['6'], the pinned pack has ['5']" in capsys.readouterr().err


def test_an_empty_pack_value_is_not_defined(repo: Path) -> None:
    """The pack has license_allow_list: [], and the vendored extension lists patterns."""
    (repo / "docs/guardrails/shell/profile.thresholds.yml").write_text(f"{PACK}license_allow_list: []\n")
    vendor(repo, 'a_max: 5\nlicense_allow_list:\n  - "MIT"\n')
    assert drift.main([str(repo), "--extra", "license_allow_list vuln_fail_on_severity"]) == 0
