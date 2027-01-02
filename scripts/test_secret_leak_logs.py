"""The leak check reads the logs of the containers that the job started (CMN-BUG-16.2)."""

from __future__ import annotations

from pathlib import Path

import yaml
from release_steps import WORKFLOWS, run, step

# "ps" lists the ids of the file "ids". "logs" fails for a container that is gone.
DOCKER = """#!/bin/sh
case "$1" in
ps) while read -r id; do echo "$id name-$id"; done < ids ;;
logs) [ "$2" != gone ] && echo "log of $2" ;;
esac
"""


def collect(tmp_path: Path, before: str, after: str) -> tuple[int, list[str]]:
    """Run the step before the test command and the step after it."""
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "docker").write_text(DOCKER)
    (tmp_path / "bin" / "docker").chmod(0o755)
    env = {"RUNNER_TEMP": str(tmp_path)}
    (tmp_path / "ids").write_text(before)
    assert run(tmp_path, step("common-secret-leak.yml", "leak", "List the containers"), **env)[0] == 0
    (tmp_path / "ids").write_text(after)
    code, _ = run(tmp_path, step("common-secret-leak.yml", "leak", "Collect the container logs"), **env)
    return code, sorted(path.name for path in (tmp_path / "container-logs").iterdir())


def test_a_container_of_another_job_is_not_read(tmp_path: Path) -> None:
    """It was there before the test command, and it may be gone afterwards."""
    assert collect(tmp_path, "other\ngone\n", "other\nnew\n") == (0, ["name-new.log"])


def test_a_started_container_that_cannot_be_read_fails(tmp_path: Path) -> None:
    """Its log is not proven clean (CI-035)."""
    assert collect(tmp_path, "", "gone\n")[0] != 0


def test_the_list_is_taken_before_the_test_command() -> None:
    """Afterwards it would name the containers of the job too."""
    steps = yaml.safe_load((WORKFLOWS / "common-secret-leak.yml").read_text())["jobs"]["leak"]["steps"]
    names = [item.get("name", "") for item in steps]
    assert names.index("List the containers that exist already") < names.index("Run the test with the marked values")
