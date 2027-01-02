"""The curl download is bounded in time and stays on https (CMN-SEC-01)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "fetch-verified.sh"


def test_curl_is_bounded_and_https_only(tmp_path: Path) -> None:
    """A stub curl logs its arguments."""
    stub = tmp_path / "curl"
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$*" > "$LOG"\n')
    stub.chmod(0o755)
    env = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "LOG": str(tmp_path / "log")}
    script = f'source "{SCRIPT}"; download https://example.invalid/file "{tmp_path}/out"'
    subprocess.run(["bash", "-c", script], env=env, check=True)
    arguments = (tmp_path / "log").read_text()
    assert "--connect-timeout 15 " in arguments
    assert "--max-time 300 " in arguments
    assert "--proto =https " in arguments
