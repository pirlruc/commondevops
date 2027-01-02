"""read-thresholds.sh returns a value, never a comment or a quote (CI-035)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent / "read-thresholds.sh"


def read(tmp_path: Path, line: str) -> subprocess.CompletedProcess[str]:
    """Ask for the key a of a one-line profile."""
    profile = tmp_path / "profile.yml"
    profile.write_text(line + "\n")
    return subprocess.run(["bash", str(SCRIPT), "a", str(profile)], capture_output=True, text=True, check=False)


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("a: 5", "5"),
        ("a: 5 # x", "5"),
        ("a: 5\r", "5"),
        ('a: "127.0.0.1"', "127.0.0.1"),
        ("a: 'high' # x", "high"),
        ('a: "x # y"', "x # y"),
        ("a: x#y", "x#y"),
    ],
)
def test_the_value_is_returned(tmp_path: Path, line: str, value: str) -> None:
    """Without the comment and the quotes."""
    result = read(tmp_path, line)
    assert (result.returncode, result.stdout) == (0, value + "\n")


@pytest.mark.parametrize("line", ["a:", "a: # empty", 'a: ""', "a: '' # x", 'a: "open', "b: 1"])
def test_no_value_fails(tmp_path: Path, line: str) -> None:
    """A missing key, an empty value, and an open quote fail closed."""
    result = read(tmp_path, line)
    assert (result.returncode, result.stdout) == (1, "")
