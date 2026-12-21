"""Run the publish and verify steps of the release workflows with stub tools."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
RELEASES = ["common-release.yml", "common-release-sign.yml"]


def step(workflow: str, job: str, name: str) -> str:
    """Return the script of the step whose name starts with ``name``."""
    parsed = yaml.safe_load((WORKFLOWS / workflow).read_text())
    steps = parsed["jobs"][job]["steps"]
    return str(next(item["run"] for item in steps if item.get("name", "").startswith(name)))


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A workspace with one release file and stubs that log their arguments."""
    (tmp_path / "bin").mkdir()
    for tool in ("gh", "cosign"):
        stub = tmp_path / "bin" / tool
        stub.write_text(
            f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n'
            'case " $FAIL " in *" $1-$2 "* | *" $1 "*) exit 1 ;; esac\n'
        )
        stub.chmod(0o755)
    (tmp_path / "release-out").mkdir()
    (tmp_path / "release-out" / "app.tgz").write_text("x")
    return tmp_path


def run(work: Path, script: str, **env: str) -> tuple[int, str]:
    """Run a step with bash and return its exit code and the tool log."""
    log = work / "log"
    log.write_text("")
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "FAIL": ""}
    result = subprocess.run(
        ["bash", "-e", "-c", script], cwd=work, env={**base, **env}, capture_output=True, check=False
    )
    return result.returncode, log.read_text()


def publish(work: Path, workflow: str, **env: str) -> tuple[int, str]:
    """Run the publish step."""
    values = {
        "TAG": "v1.0.0",
        "RELEASE_TOKEN": "",
        "GITHUB_TOKEN_FALLBACK": "t",
        "ATTACH_SBOM": "false",
        "RELEASE_ARTIFACT": "dist",
        "UPDATE_EXISTING": "false",
        **env,
    }
    return run(work, step(workflow, "release", "Create GitHub Release"), **values)


@pytest.mark.parametrize("workflow", RELEASES)
def test_default_creates_a_release(work: Path, workflow: str) -> None:
    """The default call never looks at an existing release."""
    code, log = publish(work, workflow)
    assert code == 0
    assert log == "gh release create v1.0.0 --generate-notes release-out/app.tgz\n"


@pytest.mark.parametrize("workflow", RELEASES)
def test_update_existing_uploads_without_replacing(work: Path, workflow: str) -> None:
    """An existing release gets the files. A missing one is created."""
    code, log = publish(work, workflow, UPDATE_EXISTING="true")
    assert code == 0
    assert log.endswith("gh release upload v1.0.0 release-out/app.tgz\n")
    assert "clobber" not in log
    code, log = publish(work, workflow, UPDATE_EXISTING="true", FAIL="release-view")
    assert code == 0
    assert "gh release create v1.0.0 --generate-notes release-out/app.tgz" in log


@pytest.mark.parametrize("workflow", RELEASES)
def test_nothing_to_add_fails(work: Path, workflow: str) -> None:
    """An existing release and no file is an error. A new release needs no file."""
    code, _ = publish(work, workflow, UPDATE_EXISTING="true", RELEASE_ARTIFACT="")
    assert code == 1
    assert publish(work, workflow, RELEASE_ARTIFACT="")[0] == 0


@pytest.mark.parametrize(("broken", "expected"), [("", 0), ("verify-blob", 1), ("attestation", 1)])
def test_sign_verifies_before_it_publishes(work: Path, broken: str, expected: int) -> None:
    """A bad signature or provenance stops the job (SC-SIGN-004)."""
    script = step("common-release-sign.yml", "release", "Verify signatures")
    values = {"SUBJECTS": "release-out/app.tgz\n", "PROVENANCE": "p.jsonl", "GITHUB_REPOSITORY": "o/r"}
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


@pytest.mark.parametrize(
    ("event", "action", "tag", "accepted"),
    [
        ("release", "published", "v1.0.0", True),
        ("push", "", "v1.0.0", True),
        ("push", "", "", False),
        ("release", "edited", "v1.0.0", False),
        ("workflow_dispatch", "", "v1.0.0", False),
    ],
)
def test_digest_triggers(work: Path, event: str, action: str, tag: str, accepted: bool) -> None:
    """A published release and a tag push reach the image check. Others stop."""
    script = step("common-release-digests.yml", "digests", "Append digest table")
    values = {"DEPRECATED_SCRIPTS_REF": "", "IMAGES": "", "OWNER": "o"}
    log = work / "log"
    result = subprocess.run(
        ["bash", "-c", script],
        cwd=work,
        env={"PATH": os.environ["PATH"], "EVENT": event, "ACTION": action, "TAG": tag, "LOG": str(log), **values},
        capture_output=True,
        text=True,
        check=False,
    )
    assert ("pass at least one image ref" in result.stdout) is accepted
