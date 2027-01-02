"""The Python fallback of fetch-verified.sh has a time limit and takes https only (CMN-SEC-01)."""

from __future__ import annotations

import io
import re
import sys
import urllib.request
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parent / "fetch-verified.sh").read_text(encoding="utf-8")
CODE = re.search(r"python3 -c '([^']*)'", SCRIPT).group(1)


class Response(io.BytesIO):
    """An answer with the address after its redirects."""

    def __init__(self, url: str) -> None:
        """Keep the address."""
        super().__init__(b"content")
        self.url = url

    def geturl(self) -> str:
        """Return the address."""
        return self.url


def download(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, url: str, final: str) -> list[object]:
    """Run the embedded code and return the time limit of each request."""
    limits: list[object] = []

    def urlopen(address: str, timeout: float | None = None) -> Response:
        limits.append(timeout)
        return Response(final)

    def urlretrieve(address: str, target: str) -> None:
        limits.append(None)
        Path(target).write_bytes(b"content")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(urllib.request, "urlretrieve", urlretrieve)
    monkeypatch.setattr(sys, "argv", ["-c", url, str(tmp_path / "file")])
    exec(compile(CODE, "fetch-verified", "exec"), {})
    return limits


def test_a_download_has_a_time_limit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A server that stops answering does not hold the job."""
    assert download(monkeypatch, tmp_path, "https://x.invalid/a", "https://x.invalid/a") == [60]
    assert (tmp_path / "file").read_bytes() == b"content"


@pytest.mark.parametrize(
    ("url", "final"),
    [
        ("http://x.invalid/a", "http://x.invalid/a"),
        ("file:///etc/hostname", "file:///etc/hostname"),
        ("https://x.invalid/a", "http://x.invalid/a"),
    ],
)
def test_only_https_is_downloaded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, url: str, final: str) -> None:
    """A redirect to another scheme is refused too."""
    with pytest.raises(SystemExit, match="only https"):
        download(monkeypatch, tmp_path, url, final)
    assert not (tmp_path / "file").exists()
