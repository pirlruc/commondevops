"""The aggregate does not pass when no needed job ran (CI-073)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from release_steps import run, step


@pytest.mark.parametrize(
    ("results", "allow", "code"),
    [
        (("success",), "false", 0),
        (("success", "skipped"), "false", 0),
        (("skipped",), "false", 1),
        (("skipped", "skipped"), "false", 1),
        (("skipped",), "true", 0),
        (("skipped", "failure"), "true", 1),
    ],
)
def test_all_skipped_needs_the_input(tmp_path: Path, results: tuple[str, ...], allow: str, code: int) -> None:
    """A skipped job passes only next to a job that ran, or when the caller says so."""
    needs = {f"job{number}": {"result": result} for number, result in enumerate(results)}
    script = step("common-required-jobs.yml", "aggregate", "Require success")
    assert run(tmp_path, script, RESULTS=json.dumps(needs), ALLOW_ALL_SKIPPED=allow)[0] == code
