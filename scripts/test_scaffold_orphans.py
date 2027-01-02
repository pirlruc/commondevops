"""The orphans input turns the orphan report of issues-sync into a failure (CMN-ORPHAN-001)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step

# --help names the flag only for a script that has it.
PYTHON = """#!/bin/sh
case "$*" in
*--help) [ "$FLAG" = yes ] && echo "  --fail-on-orphans" ;;
*) echo "sync $*" >> "$LOG" ;;
esac
exit 0
"""


def validate(tmp_path: Path, orphans: str, flag: str = "yes") -> tuple[int, str]:
    """Run the issues-sync step with a stub sync script."""
    (tmp_path / "_commondevops" / "scripts").mkdir(parents=True)
    (tmp_path / "_commondevops" / "scripts" / "issues-sync.py").write_text("")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "issues.yml").write_text("")
    venv = tmp_path / ".ci-venv" / "bin"
    venv.mkdir(parents=True)
    for name, text in (("python", PYTHON), ("pip", "#!/bin/sh\n")):
        (venv / name).write_text(text)
        (venv / name).chmod(0o755)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "python3").write_text("#!/bin/sh\n")
    (tmp_path / "bin" / "python3").chmod(0o755)
    script = step("common-scaffold-verify.yml", "verify", "issues-sync")
    return run(tmp_path, script, ORPHANS=orphans, FLAG=flag, SCRIPTS_REF="", GITHUB_REPOSITORY="o/r")


def test_fail_passes_the_flag_and_the_repository(tmp_path: Path) -> None:
    """issues-sync exits 1 on an orphan then."""
    code, log = validate(tmp_path, "fail")
    assert code == 0
    assert log.splitlines()[-1].endswith("--validate-only --fail-on-orphans --repo o/r")


@pytest.mark.parametrize(("orphans", "flag"), [("warn", "yes"), ("fail", "no")])
def test_otherwise_the_report_stays_a_warning(tmp_path: Path, orphans: str, flag: str) -> None:
    """Also with a script that does not know the flag."""
    code, log = validate(tmp_path, orphans, flag)
    assert code == 0
    assert log.splitlines()[-1].endswith("--validate-only")


def test_another_value_fails(tmp_path: Path) -> None:
    """A typo does not switch the check off."""
    assert validate(tmp_path, "error")[0] == 1


def test_the_default_is_warn() -> None:
    """The next major release changes it to fail."""
    workflow = yaml.safe_load((WORKFLOWS / "common-scaffold-verify.yml").read_text())
    for trigger in ("workflow_call", "workflow_dispatch"):
        assert workflow[True][trigger]["inputs"]["orphans"]["default"] == "warn"
