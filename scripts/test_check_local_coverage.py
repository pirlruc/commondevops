"""Tests for the list of CI jobs that a local run covered (CI-008)."""

from __future__ import annotations

from pathlib import Path

import check_local_coverage as clc
import pytest

FLOW = "jobs:\n  ops: {uses: ./x.yml}\n  tests: {}\n  image: {}\n  nightly: {}\n"
LOG = """==> fetch
ok: ops / lint (3 s)
FAILED: ops / docs (1 s)

Not run here. CI runs these:
  image: needs another runner
  ops / scan: uses org/scan-action

Off for a pull request:
  nightly: its condition is false

2 jobs ran, 1 failed
"""


@pytest.mark.parametrize(
    ("options", "code", "text"),
    [
        (["--ran", "tests"], 0, "  ops: ran\n  tests: ran\n  image: needs another runner\n  nightly: its condition is false"),
        (["--skipped", "tests: needs a device"], 0, "  tests: needs a device"),
        ([], 1, "tests: the local run neither ran nor named this job (CI-008)"),
        (["--skipped", "tests"], 1, "tests: the local run neither ran nor named this job (CI-008)"),
        (["--ran", "tests", "--ran", "old"], 1, "old: is not a job of ci.yml"),
    ],
)
def test_every_job_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], options: list[str], code: int, text: str
) -> None:
    """A job in no list, a skip without a reason, and a name without a job fail."""
    (tmp_path / "ci.yml").write_text(FLOW)
    (tmp_path / "log").write_text(LOG)
    assert clc.main([str(tmp_path / "ci.yml"), "--log", str(tmp_path / "log"), *options]) == code
    captured = capsys.readouterr()
    assert text in captured.out + captured.err


def test_a_workflow_without_a_job_is_an_error(tmp_path: Path) -> None:
    """There is nothing to cover (CI-035)."""
    (tmp_path / "ci.yml").write_text("on: push\n")
    assert clc.main([str(tmp_path / "ci.yml")]) == 1
