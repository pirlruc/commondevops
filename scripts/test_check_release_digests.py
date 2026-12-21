"""Tests for the published-digest check. No network and no gh."""

from __future__ import annotations

import json
from pathlib import Path

import check_release_digests as digests
import pytest

NEW = "sha256:" + "a" * 64
AMD = "sha256:" + "b" * 64
OLD = "sha256:" + "c" * 64


def row(name: str, tag: str, *shas: str) -> str:
    """One line of a release digest table."""
    return f"| `ghcr.io/pirlruc/{name}:{tag}` | " + " | ".join(f"`{sha}`" for sha in shas)


# Newest first: 6.20.0 republished ci-lint only, 6.18.0 published both.
BODIES = [
    "notes that name ghcr.io/pirlruc/ci-iac:6.18.0 with no digest",
    row("ci-lint", "6.20.0-debian", NEW, AMD),
    "\n".join([row("ci-lint", "6.18.0", OLD), row("ci-iac", "6.18.0", NEW)]),
]


def write(root: Path, pin: str, name: str = ".github/workflows/a.yml") -> None:
    """Write one pinned file."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"image: ghcr.io/pirlruc/{pin}\n")


@pytest.fixture(autouse=True)
def releases(monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve BODIES through a gh stub, with one draft that is skipped."""

    def fake(_root: Path, *args: str) -> str:
        if args[1] == "list":
            tags = [{"tagName": str(i), "isDraft": False} for i in range(len(BODIES))]
            return json.dumps([{"tagName": "draft", "isDraft": True}, *tags])
        return BODIES[int(args[2])]

    monkeypatch.setattr(digests, "_gh", fake)


@pytest.mark.parametrize(
    "pin",
    [
        f"ci-lint@{AMD}",
        f"ci-lint:6.20.0@{AMD}",
        f"ci-iac:6.18.0@{NEW}",
        f"someone-else@{OLD}",
    ],
)
def test_current_pins_pass(tmp_path: Path, pin: str) -> None:
    """Each image is compared with the newest release that lists it."""
    write(tmp_path, pin)
    assert digests.main(["x", str(tmp_path)]) == 0


@pytest.mark.parametrize(
    ("pin", "name"),
    [
        (f"ci-lint@{OLD}", ".github/workflows/a.yml"),
        (f"ci-lint:6.18.0@{OLD}", ".github/workflows/a.yml"),
        (f"ci-lint:6.20.0@{OLD}", ".github/workflows/a.yml"),
        (f"ci-iac@{OLD}", "scripts/local.sh"),
    ],
)
def test_stale_pins_fail(
    tmp_path: Path, pin: str, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare digest, an old tag, and a wrong digest under the right tag fail."""
    write(tmp_path, pin, name)
    assert digests.main(["x", str(tmp_path)]) == 1
    assert name in capsys.readouterr().err


def test_no_published_image(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A repository without images has nothing to compare."""
    monkeypatch.setattr(digests, "release_bodies", lambda _root: ["notes"])
    assert digests.main(["x", str(tmp_path)]) == 0
