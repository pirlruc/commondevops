"""A gate that did not run its check says so (CI-035, CMN-GATEINT-001)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import step

GH = '#!/bin/sh\necho "gh $*" >> "$LOG"\n[ -z "$FAIL" ] || exit 1\ncase "$*" in *DELETE*) ;; *) printf "%b" "$ROWS" ;; esac\n'


def run(work: Path, script: str, **env: str) -> tuple[int, str]:
    """Run a step with a stub gh and return its code and output."""
    (work / "bin").mkdir(exist_ok=True)
    stub = work / "bin" / "gh"
    stub.write_text(GH)
    stub.chmod(0o755)
    base = {"PATH": f"{work / 'bin'}:/usr/bin:/bin", "LOG": str(work / "log"), "REPO": "me/app", "FAIL": "", "ROWS": ""}
    base |= {"GITHUB_STEP_SUMMARY": str(work / "summary")}
    done = subprocess.run(
        ["bash", "-e", "-c", script], cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize("name", ["Delete container-image*", "Delete pull and tag"])
def test_the_sweep_fails_without_a_list(tmp_path: Path, name: str) -> None:
    """A failed API call looked like an empty list."""
    script = step("artifact-sweep.yml", "sweep", name)
    assert run(tmp_path, script, FAIL="1")[0] != 0
    code, output = run(tmp_path, script)
    assert (code, "deleted 0 " in output) == (0, True)
    code, output = run(tmp_path, script, ROWS="1\\ta b\\tk\\n2\\tc\\td\\n")
    assert (code, "deleted 2 " in output) == (0, True), output


@pytest.mark.parametrize("name", ["common-supply-chain.yml", "common-scorecard.yml"])
def test_a_failed_upload_is_reported(tmp_path: Path, name: str) -> None:
    """Code scanning kept its old results without a word."""
    script = step(name, "upload-sarif", "Report a failed upload")
    for download, upload in (("success", "success"), ("success", "failure"), ("failure", "skipped")):
        code, output = run(tmp_path, script, DOWNLOAD=download, UPLOAD=upload)
        assert code == 0
        assert ("::warning::" in output) == (upload != "success")
