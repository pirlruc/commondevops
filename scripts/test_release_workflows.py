"""Run the publish step of the release workflows with stub tools."""

from __future__ import annotations

from pathlib import Path

import pytest
from release_steps import run, step, workspace

RELEASES = ["common-release.yml", "common-release-sign.yml"]


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A workspace with one release file and stub tools."""
    return workspace(tmp_path)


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
    (work / "release-out" / "app.tgz").unlink()
    code, _ = publish(work, workflow, UPDATE_EXISTING="true", RELEASE_ARTIFACT="")
    assert code == 1
    assert publish(work, workflow, RELEASE_ARTIFACT="")[0] == 0
