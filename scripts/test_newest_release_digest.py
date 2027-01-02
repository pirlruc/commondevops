"""A scheduled rescan reads the image of the newest release (CI-029)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import newest_release_digest as n
import pytest

A, B, C = (f"sha256:{letter * 64}" for letter in "abc")
IMAGE = "ghcr.io/me/x"


def release(tag: str, *rows: str, **flags: bool) -> dict[str, object]:
    """Return one release of the API."""
    return {"tag_name": tag, "body": "\n".join(rows), "draft": False, "prerelease": False, **flags}


def row(tag: str, index: str, platform: str = "") -> str:
    """Return one row of the digest table."""
    return f"| `{IMAGE}:{tag}` | `{index}` | {f'linux/amd64 `{platform}`' if platform else ''} |"


def registry(*tags: str) -> Callable[[str], bool]:
    """Return a probe that finds only these tags."""
    return lambda reference: reference.removeprefix(f"{IMAGE}:") in tags


def test_the_newest_release_with_the_image_wins() -> None:
    """A release that did not publish the image is skipped."""
    rows = (row("2.0.0", A, B), row("2.0.0-debian", C))
    items = [release("v3.0.0"), release("v2.0.0", *rows), release("v1.0.0", row("1.0.0", C))]
    probe = registry("2.0.0", "2.0.0-debian", "1.0.0")
    assert n.newest(IMAGE, "", items, probe) == f"2.0.0@{B}"
    assert n.newest(IMAGE, "-debian", items, probe) == f"2.0.0-debian@{C}"


def test_a_published_image_without_a_digest_section_fails() -> None:
    """The scan would read the image before it."""
    items = [release("v2.0.0"), release("v1.0.0", row("1.0.0", A))]
    with pytest.raises(ValueError, match="release v2.0.0 published ghcr.io/me/x:2.0.0"):
        n.newest(IMAGE, "", items, registry("2.0.0", "1.0.0"))
    with pytest.raises(ValueError, match="cannot read ghcr.io/me/x:1.0.0"):
        n.newest(IMAGE, "", items, registry())
    with pytest.raises(ValueError, match="no release lists a digest"):
        n.newest(IMAGE, "-alpine", items, registry())
    assert n.digest_in(f"| `{IMAGE}:1` | none |", f"{IMAGE}:1") == ""


@pytest.mark.parametrize(
    "entries",
    [
        [{"results_artifact": "a"}],
        [{"results_artifact": "a", "image": "x", "release_image": IMAGE}],
        [{"results_artifact": "a", "release_image": f"{IMAGE}:1"}],
        [{"results_artifact": "a", "release_image": IMAGE, "tag_suffix": "x y"}],
        [{"results_artifact": "a", "release_image": IMAGE}] * 2,
    ],
)
def test_a_wrong_entry_fails(entries: list[dict[str, str]]) -> None:
    """An entry names one image in one way."""
    with pytest.raises(ValueError, match="entry needs|without a tag|two entries"):
        n.wanted(json.dumps(entries))


@pytest.mark.parametrize(
    ("code", "text", "result"), [(0, "", True), (1, "manifest unknown", False), (1, "denied", None)]
)
def test_a_registry_error_is_not_a_missing_tag(
    monkeypatch: pytest.MonkeyPatch, code: int, text: str, result: bool | None
) -> None:
    """Without access, the check would pass on an old image."""
    done = subprocess.CompletedProcess([], code, "", text)
    monkeypatch.setattr(n.subprocess, "run", lambda *_, **__: done)
    if result is None:
        with pytest.raises(ValueError, match="cannot read"):
            n.is_published("x")
    else:
        assert n.is_published("x") is result


def test_the_output_has_no_image_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both lists are read, a literal image is left alone, and the log names the image."""
    items = [release("v2.0.0", draft=True), release("v2.0.0-rc", prerelease=True), release("v1.0.0", row("1.0.0", A))]
    monkeypatch.setattr(n.subprocess, "check_output", lambda *_, **__: json.dumps([items]))
    monkeypatch.setattr(n, "is_published", registry("1.0.0"))
    monkeypatch.setenv("REPOSITORY", "me/x")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setenv("RESCANS", json.dumps([{"results_artifact": "a", "release_image": IMAGE}, {"image": "y"}]))
    monkeypatch.setenv("POSTURE", json.dumps([{"results_artifact": "b", "release_image": IMAGE}]))
    assert n.main() == 0
    assert (tmp_path / "out").read_text() == f'refs={{"a": "1.0.0@{A}", "b": "1.0.0@{A}"}}\n'
    assert f"{IMAGE}:1.0.0@{A}" in capsys.readouterr().out
    monkeypatch.setenv("POSTURE", "[{}]")
    assert n.main() == 1
    assert "::error::" in capsys.readouterr().out
