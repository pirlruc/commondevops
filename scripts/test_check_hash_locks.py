"""Hash-locked files resolve before a job installs them (CMN-LOCKCHK-001).

A lock can carry a pin and a hash on every line and still fail to install,
because a package it needs is missing. Only a resolve for the target Python
shows that, so the check runs one dry install per lock in an empty environment
of that version.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_hash_locks as chl

SETTINGS = chl.Settings("uv", "3.13", Path("/scratch"))
GOOD = "six==1.17.0 \\\n    --hash=sha256:aa \\\n    --hash=sha256:bb\n    # via x\n"


def ok(command: list[str]) -> subprocess.CompletedProcess[str]:
    """A pip that resolves everything."""
    return subprocess.CompletedProcess(command, 0, "", "")


def missing(command: list[str]) -> subprocess.CompletedProcess[str]:
    """A resolver that stops on an unpinned transitive package."""
    if command[1] != "pip":
        return ok(command)
    err = "ERROR: In --require-hashes mode, all requirements must have their versions pinned with ==. These do not:\n    click from https://x"
    return subprocess.CompletedProcess(command, 1, "", err)


def write(root: Path, name: str, text: str) -> None:
    """Write one file below root."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_a_full_lock_passes(tmp_path: Path) -> None:
    """Pinned, hashed, and resolvable."""
    write(tmp_path, "locks/a.txt", "--index-url https://pypi.org/simple\n" + GOOD)
    assert chl.check(tmp_path, ["locks/*.txt"], SETTINGS, run=ok) == []


def test_a_missing_transitive_pin_fails(tmp_path: Path) -> None:
    """The case that only an install shows."""
    write(tmp_path, "a.txt", GOOD)
    [error] = chl.check(tmp_path, ["a.txt"], SETTINGS, run=missing)
    assert error.startswith(str(tmp_path / "a.txt"))
    assert "click" in error


def test_uv_resolves_for_the_target_version() -> None:
    """One environment of the target version, then one dry run per lock."""
    assert chl.venv_command("uv", "3.13", Path("/s/v")) == ["uv", "venv", "--quiet", "--no-config", "--python", "3.13", "/s/v"]
    command = chl.resolve_command("uv", Path("a.txt"), Path("/s/v"))
    assert command[:5] == ["uv", "pip", "install", "--dry-run", "--require-hashes"]
    assert command[-2:] == ["--python", "/s/v"]


def test_no_environment_fails(tmp_path: Path) -> None:
    """A target version that uv cannot provide fails closed."""
    write(tmp_path, "a.txt", GOOD)

    def no_python(command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 2, "", "error: No interpreter found for Python 3.99")

    assert chl.check(tmp_path, ["a.txt"], chl.Settings("uv", "3.99", tmp_path), run=no_python) == [
        "no Python 3.99 environment: error: No interpreter found for Python 3.99"
    ]
