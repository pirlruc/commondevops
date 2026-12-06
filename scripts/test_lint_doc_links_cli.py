"""CLI smoke tests for lint-doc-links.py."""

from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).with_name("lint-doc-links.py")


def _run_cli(root: Path) -> subprocess.CompletedProcess[str]:
    """Run ``lint-doc-links.py`` against ``root``."""
    return subprocess.run(
        ["python3", str(SCRIPT), "--root", str(root)],
        check=False,
        capture_output=True,
        text=True,
    )


def test_cli_pass_fail_and_empty_tree(tmp_path: Path) -> None:
    """The CLI handles empty trees, valid links, directory links, and broken links."""
    assert _run_cli(tmp_path).returncode == 1
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("ok\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("[a](docs/a.md)\n", encoding="utf-8")
    assert _run_cli(tmp_path).returncode == 0
    (tmp_path / "README.md").write_text("[d](docs) [m](nope.md)\n", encoding="utf-8")
    bad = _run_cli(tmp_path)
    assert bad.returncode == 1
    assert "directory target" in bad.stdout
    assert "nope.md" in bad.stdout
