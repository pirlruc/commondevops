"""A scheduled build moves ``latest`` without a release (CI-029)."""

from __future__ import annotations

import json

import newest_release_digest as n
import pytest

A, B, C = (f"sha256:{letter * 64}" for letter in "abc")
IMAGE = "ghcr.io/me/x"


def manifest(digest: str, architecture: str = "amd64") -> dict[str, object]:
    """Return one image of ``docker manifest inspect --verbose``."""
    return {"Descriptor": {"digest": digest, "platform": {"os": "linux", "architecture": architecture}}}


@pytest.mark.parametrize(
    ("found", "result"),
    [
        ([manifest(C, "arm64"), manifest(A)], f"1.0.0@{A}"),
        ([manifest(C, "arm64"), manifest(B)], f"latest-debian@{B}"),
        (manifest(B), f"latest-debian@{B}"),
        (None, f"1.0.0@{A}"),
    ],
)
def test_a_rebuilt_latest_is_scanned(monkeypatch: pytest.MonkeyPatch, found: object, result: str) -> None:
    """A scheduled build has no release, and an image without that tag keeps its release."""
    monkeypatch.setattr(n, "is_published", lambda _: found is not None)
    monkeypatch.setattr(n.subprocess, "check_output", lambda *_, **__: json.dumps(found))
    assert n.newest_image(IMAGE, "-debian", f"1.0.0@{A}") == result


def test_a_latest_without_our_platform_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """The scan reads linux/amd64."""
    monkeypatch.setattr(n, "is_published", lambda _: True)
    monkeypatch.setattr(n.subprocess, "check_output", lambda *_, **__: json.dumps([manifest(B, "arm64")]))
    with pytest.raises(ValueError, match="has no linux/amd64 image"):
        n.latest_digest(IMAGE)
