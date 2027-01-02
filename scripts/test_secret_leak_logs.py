"""The leak check reads the logs of the containers that the job started (CMN-BUG-16.2)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step

# "ps" lists the ids of the file "ids". "logs" fails for a container that is gone,
# and prints the file "log-<id>" when there is one.
DOCKER = """#!/bin/sh
case "$1" in
ps) while read -r id; do echo "$id name-$id"; done < ids ;;
logs) [ "$2" != gone ] && { cat "log-$2" 2>/dev/null || echo "log of $2"; } ;;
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


def test_a_foreign_container_removed_after_the_list_is_not_read(tmp_path: Path) -> None:
    """``docker ps`` still names it, and ``docker logs`` would fail."""
    assert collect(tmp_path, "gone\n", "gone\nnew\n") == (0, ["name-new.log"])


@pytest.mark.parametrize(("marked", "code"), [("other", 0), ("new", 1)])
def test_only_a_marked_value_of_the_job_fails(tmp_path: Path, marked: str, code: int) -> None:
    """The log of another job can hold the value. The log of this job cannot."""
    value = "marker-value-1234"
    (tmp_path / f"log-{marked}").write_text(f"login {value}\n")
    assert collect(tmp_path, "other\n", "other\nnew\n")[0] == 0
    (tmp_path / "markers").write_text(f"password={value}\n")
    (tmp_path / "dump.sql").write_text("select 1;\n")
    (tmp_path / "_commondevops").symlink_to(WORKFLOWS.parents[1])
    script = step("common-secret-leak.yml", "leak", "Search for the marked values")
    env = {"MARKERS": "markers", "SOURCES": "dump.sql", "CONTAINER_LOGS": "true", "RUNNER_TEMP": str(tmp_path)}
    assert run(tmp_path, script, **env)[0] == code


def test_a_started_container_that_cannot_be_read_fails(tmp_path: Path) -> None:
    """Its log is not proven clean (CI-035)."""
    assert collect(tmp_path, "", "gone\n")[0] != 0


def test_the_list_is_taken_before_the_test_command() -> None:
    """Afterwards it would name the containers of the job too."""
    steps = yaml.safe_load((WORKFLOWS / "common-secret-leak.yml").read_text())["jobs"]["leak"]["steps"]
    names = [item.get("name", "") for item in steps]
    assert names.index("List the containers that exist already") < names.index("Run the test with the marked values")
