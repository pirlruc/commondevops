"""The OpenTofu test step tests at least one directory and never builds shell from its name (CMN-BUG-11)."""

from __future__ import annotations

from pathlib import Path

import pytest
from release_steps import run, step


def tofu(tmp_path: Path, one: str, many: str) -> tuple[int, str]:
    """Run the step with a stub for the image runner."""
    scripts = tmp_path / "_commondevops" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "run-in-ci-iac.sh").write_text('printf "%s|" "$@" >> "$LOG"\necho >> "$LOG"\n')
    script = step("common-tofu-verify.yml", "verify", "OpenTofu test")
    env = {"GITHUB_WORKSPACE": str(tmp_path), "IMAGE": "ci-iac", "TEST_DIR": one, "TEST_DIRS": many}
    return run(tmp_path, script, **env)


def test_the_directory_is_an_argument(tmp_path: Path) -> None:
    """A quote in a name stays part of the name."""
    code, log = tofu(tmp_path, 'a"; echo x', "  b c  \n# skipped\n\n")
    assert code == 0
    command = 'ci-iac|sh|-c|cd "/workspace/$1" && tofu init -backend=false -input=false && tofu test|sh|'
    assert log.splitlines() == [command + 'a"; echo x|', command + "b c|"]


@pytest.mark.parametrize("many", ["# none", "\n   \n"])
def test_no_directory_fails(tmp_path: Path, many: str) -> None:
    """The inputs ask for a test, so a run without one is not a pass."""
    assert tofu(tmp_path, "", many)[0] == 1
