"""Static files, the SBOM, and a signature without provenance in common-release-sign.

The job can write a release, so every file it adds must come from the tag, and
the scripts it runs must come from a full commit SHA.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import run, step, workspace

FLOW = "common-release-sign.yml"
SHA = "a" * 40


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A checkout with one tracked and one untracked file, and an SBOM."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "openapi.yaml").write_text("a")
    subprocess.run(["git", "add", "api"], cwd=tmp_path, check=True)
    (tmp_path / "loose.txt").write_text("b")
    (tmp_path / "sbom").mkdir()
    for name in ("sbom-cdx.json", "sbom-spdx.json"):
        (tmp_path / "sbom" / name).write_text("{}")
    return workspace(tmp_path)


def add(work: Path, files: str, sbom: str = "false") -> int:
    """Run the step that adds files."""
    script = step(FLOW, "release", "Add static files")
    return run(work, script, STATIC_FILES=files, GENERATE_SBOM=sbom, RUNNER_TEMP=str(work))[0]


def test_a_tracked_file_and_the_sbom_are_published_with_checksums(work: Path) -> None:
    """Comments and blank lines in the list are ignored."""
    assert add(work, "\n  api/openapi.yaml  \n# note\n", sbom="true") == 0
    names = {path.name for path in (work / "release-out").iterdir()}
    assert {"openapi.yaml", "openapi.yaml.sha256", "sbom-cdx.json", "sbom-spdx.json.sha256"} <= names
    check = subprocess.run(["sha256sum", "-c", "openapi.yaml.sha256"], cwd=work / "release-out", check=False)
    assert check.returncode == 0


@pytest.mark.parametrize("files", ["loose.txt", "typo.yaml", "# note", "../outside", "api"])
def test_a_file_that_the_tag_does_not_hold_fails(work: Path, files: str) -> None:
    """Only a tracked file of the tag is published."""
    assert add(work, files) == 1


def test_a_duplicate_name_fails(work: Path) -> None:
    """Two assets cannot have one name."""
    assert add(work, "api/openapi.yaml\napi/openapi.yaml") == 1


@pytest.mark.parametrize(
    ("ref", "attach", "repository", "code"),
    [
        (SHA, "false", "o/caller", 0),
        ("", "false", "o/caller", 1),
        ("main", "false", "o/caller", 1),
        (SHA, "true", "o/caller", 1),
    ],
)
def test_the_sbom_needs_a_commit(work: Path, ref: str, attach: str, repository: str, code: int) -> None:
    """The job can write a release, so a branch is rejected."""
    script = step(FLOW, "release", "Check the SBOM inputs")
    env = {"SCRIPTS_REF": ref or SHA, "EXPLICIT": ref, "ATTACH_SBOM": attach, "GITHUB_REPOSITORY": repository}
    assert run(work, script, **env)[0] == code


@pytest.mark.parametrize(("attest", "calls"), [("true", 1), ("false", 0)])
def test_a_signature_without_provenance_is_still_verified(work: Path, attest: str, calls: int) -> None:
    """attest false skips only the attestation."""
    script = step(FLOW, "release", "Verify signatures")
    env = {"SUBJECTS": "release-out/app.tgz", "PROVENANCE": "p", "GITHUB_REPOSITORY": "o/r", "ATTEST": attest}
    code, log = run(work, script, **env)
    assert code == 0
    assert log.count("cosign verify-blob") == 1
    assert log.count("gh attestation verify") == calls


def test_static_files_reach_the_release_without_an_artifact(work: Path) -> None:
    """release_artifact is optional."""
    script = step(FLOW, "release", "Create GitHub Release")
    env = {
        "RELEASE_TOKEN": "",
        "GITHUB_TOKEN_FALLBACK": "t",
        "TAG": "v1.0.0",
        "ATTACH_SBOM": "false",
        "RELEASE_ARTIFACT": "",
        "UPDATE_EXISTING": "false",
    }
    code, log = run(work, script, **env)
    assert code == 0
    assert "release-out/app.tgz" in log
