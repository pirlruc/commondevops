"""Command-line test for the workflow job checks (CI-034, CI-071)."""

from __future__ import annotations

from pathlib import Path

import check_workflow_jobs as cwj
import pytest
import yaml
from test_check_workflow_jobs import workflow


def test_main_reports_each_problem(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The bare key on parses as True in YAML 1.1 and is still read."""
    assert cwj.main(["check", str(tmp_path)]) == 1
    good = tmp_path / "good.yml"
    good.write_text("on:\n  push:\njobs:\n  a:\n    runs-on: x\n")
    assert cwj.main(["check", str(tmp_path)]) == 0
    bad = workflow("${{ inputs.scripts_ref }}", {"contents": "read"})
    bad["jobs"]["late"] = {"needs": ["maybe"], "runs-on": "x"}
    bad["jobs"]["maybe"] = {"if": "inputs.run", "runs-on": "x"}
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(bad))
    assert cwj.main(["check", str(tmp_path)]) == 1
    printed = capsys.readouterr().err
    assert "bad.yaml: late: needs skippable job(s) maybe" in printed
    assert "bad.yaml: build: an empty scripts_ref" in printed
