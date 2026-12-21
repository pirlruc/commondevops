"""Run the verify step of common-release-sign with stub tools (SC-SIGN-004)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step, workspace


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A workspace with one release file and stub tools."""
    return workspace(tmp_path)


@pytest.mark.parametrize(("broken", "expected"), [("", 0), ("verify-blob", 1), ("attestation", 1)])
def test_sign_verifies_before_it_publishes(work: Path, broken: str, expected: int) -> None:
    """A bad signature or provenance stops the job (SC-SIGN-004)."""
    script = step("common-release-sign.yml", "release", "Verify signatures")
    values = {"SUBJECTS": "release-out/app.tgz\n", "PROVENANCE": "p.jsonl", "GITHUB_REPOSITORY": "o/r", "ATTEST": "true"}
    code, log = run(work, script, FAIL=broken, **values)
    assert code == expected
    assert "--certificate-github-workflow-repository o/r release-out/app.tgz" in log
    if not expected:
        assert "gh attestation verify release-out/app.tgz --bundle p.jsonl --repo o/r" in log


def test_verify_runs_between_attest_and_publish() -> None:
    """The order decides whether an unverified file can reach a release."""
    parsed = yaml.safe_load((WORKFLOWS / "common-release-sign.yml").read_text())
    names = [item.get("name", "") for item in parsed["jobs"]["release"]["steps"]]
    order = [next(i for i, n in enumerate(names) if n.startswith(p)) for p in ("Attest", "Verify", "Create")]
    assert order == sorted(order)
