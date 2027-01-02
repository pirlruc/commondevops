"""A second start of the mock-api action stops the first server (CMN-BUG-10)."""

from __future__ import annotations

import os
import select
import signal
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def ended(server: int) -> bool:
    """Wait up to 10 s for the end of the process behind a pidfd."""
    return bool(select.select([server], [], [], 10)[0])


def test_the_old_server_is_stopped(tmp_path: Path) -> None:
    """Its pid file is read before the folder is removed."""
    action = yaml.safe_load((ROOT / ".github/actions/mock-api/action.yml").read_text())
    script = next(item["run"] for item in action["runs"]["steps"] if item.get("id") == "start")
    env = {
        "PATH": os.environ["PATH"],
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(tmp_path / "output"),
        "PLAN": str(ROOT / "fixtures/mock-api/plan.json"),
        "SCRIPT": str(ROOT / "scripts/mock_api.py"),
    }
    servers: list[int] = []
    try:
        for _ in range(2):
            subprocess.run(["bash", "-c", script], env=env, check=True, capture_output=True, timeout=30)
            servers.append(os.pidfd_open(int((tmp_path / "mock-api" / "pid").read_text())))
        assert ended(servers[0])
        assert not select.select([servers[1]], [], [], 0)[0]
    finally:
        for server in servers:
            if not select.select([server], [], [], 0)[0]:
                signal.pidfd_send_signal(server, signal.SIGKILL)
            os.close(server)
