"""The Python fallback of fetch-verified.sh has a time limit and takes https only (CMN-SEC-01)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "fetch-verified.sh"
# Python loads this at start, so the fallback asks this stand-in and no server.
SERVER = """import io, os, pathlib, urllib.request
class Answer(io.BytesIO):
    def geturl(self):
        return os.environ["FINAL_URL"]
def urlopen(url, timeout=None):
    pathlib.Path(os.environ["LIMIT_LOG"]).write_text(str(timeout))
    return Answer(b"content")
urllib.request.urlopen = urlopen
"""


def download(root: Path, url: str, final: str) -> subprocess.CompletedProcess[str]:
    """Run ``download`` on a PATH that has Python and no curl."""
    (root / "sitecustomize.py").write_text(SERVER)
    (root / "bin").mkdir()
    (root / "bin" / "python3").symlink_to(sys.executable)
    env = {"PATH": str(root / "bin"), "PYTHONPATH": str(root), "FINAL_URL": final, "LIMIT_LOG": str(root / "limit")}
    script = f'source "{SCRIPT}"; download "$1" "$2"'
    command = [str(shutil.which("bash")), "-c", script, "bash", url, str(root / "file")]
    return subprocess.run(command, env=env, capture_output=True, text=True, check=False)


def test_a_download_has_a_time_limit(tmp_path: Path) -> None:
    """A server that stops answering does not hold the job."""
    done = download(tmp_path, "https://x.invalid/a", "https://x.invalid/a")
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "limit").read_text() == "60"
    assert (tmp_path / "file").read_bytes() == b"content"


@pytest.mark.parametrize(
    ("url", "final"),
    [
        ("http://x.invalid/a", "http://x.invalid/a"),
        ("file:///etc/hostname", "file:///etc/hostname"),
        ("https://x.invalid/a", "http://x.invalid/a"),
    ],
)
def test_only_https_is_downloaded(tmp_path: Path, url: str, final: str) -> None:
    """A redirect to another scheme is refused too."""
    done = download(tmp_path, url, final)
    assert done.returncode == 1
    assert "only https://" in done.stderr
    assert not (tmp_path / "file").exists()
