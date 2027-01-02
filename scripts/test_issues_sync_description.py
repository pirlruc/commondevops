"""A Task may carry a description, as the pinned scaffold schema allows (GS-TASKTEXT-001)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SYNC = Path(__file__).resolve().parent / "issues-sync.py"
MANIFEST = """\
milestones:
  - name: M1
    epics:
      - id: X-001
        status: open
        title: One epic
        tasks:
          - id: X-001-T1
            status: open
            title: One task
            description: Why this task exists.
"""


def test_a_task_description_validates(tmp_path: Path) -> None:
    """common-scaffold-verify runs this command on the manifest of a caller."""
    (tmp_path / "issues.yml").write_text(MANIFEST, encoding="utf-8")
    command = [sys.executable, str(SYNC), "--yaml", "issues.yml", "--validate-only"]
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
