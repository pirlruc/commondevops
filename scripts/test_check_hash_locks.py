"""Hash-locked files resolve before a job installs them (CMN-LOCKCHK-001)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_hash_locks as chl
import pytest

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


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("six>=1.0 --hash=sha256:aa\n", "six>=1.0 is not pinned with =="),
        ("six==1.17.0\n", "six==1.17.0 has no --hash"),
        ("-r other.txt\n" + GOOD, "'-r' includes another file"),
        ("# only a comment\n--index-url https://x\n", "no requirement, so nothing was checked"),
    ],
)
def test_text_errors_stop_before_pip(tmp_path: Path, text: str, message: str) -> None:
    """A lock that cannot work is reported without a resolve."""
    write(tmp_path, "a.txt", text)
    calls: list[list[str]] = []

    def record(command: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return ok(command)

    errors = chl.check(tmp_path, ["a.txt"], SETTINGS, run=record)
    assert any(message in e for e in errors), errors
    assert calls == []


def test_a_pattern_without_a_file_fails(tmp_path: Path) -> None:
    """Nothing read is not a pass (CI-035)."""
    assert chl.check(tmp_path, ["missing/*.txt"], SETTINGS, run=ok) == ["missing/*.txt: no file matches, so nothing was checked"]


def test_an_unreadable_file_fails(tmp_path: Path) -> None:
    """A file that cannot be read fails closed (CI-022)."""
    write(tmp_path, "a.txt", GOOD)
    (tmp_path / "a.txt").chmod(0)
    try:
        errors = chl.check(tmp_path, ["a.txt"], SETTINGS, run=ok)
    finally:
        (tmp_path / "a.txt").chmod(0o644)
    assert len(errors) == 1
    assert "cannot read it" in errors[0]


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


def test_main_prints_errors_and_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """One line per problem, then exit 1."""
    assert chl.main([str(tmp_path), "none.txt", "--python-version", "3.13"]) == 1
    assert capsys.readouterr().out == "::error::none.txt: no file matches, so nothing was checked\n"


def test_main_passes_a_full_lock(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A pass prints a summary."""
    write(tmp_path, "a.txt", GOOD)
    assert chl.main([str(tmp_path), "a.txt", "--python-version", "3.13"], run=ok) == 0
    assert "hash locks ok" in capsys.readouterr().out
