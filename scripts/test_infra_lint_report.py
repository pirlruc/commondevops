"""common-infra-lint keeps the zizmor report, and a finding still fails (CMN-SCANUPLOAD-002)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from release_steps import step


def test_a_finding_leaves_a_report_and_fails(tmp_path: Path) -> None:
    """With --format=sarif zizmor ends with 0, so a second run decides."""
    stub = tmp_path / "zizmor"
    stub.write_text('#!/bin/sh\ncase "$*" in *--format=sarif*) echo "{}" ;; *) exit 14 ;; esac\n')
    stub.chmod(0o755)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    done = subprocess.run(
        ["bash", "-e", "-c", step("common-infra-lint.yml", "lint", "zizmor")],
        cwd=tmp_path,
        env={"PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        check=False,
    )
    assert done.returncode == 14
    assert (tmp_path / "_lint-results" / "zizmor.sarif").read_text() == "{}\n"
