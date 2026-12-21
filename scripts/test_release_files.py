"""The release publishes exactly the files that the caller names, with checksums.

The rehearsal and both release workflows call the same script, so these cases
hold for all three.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import release_files as rf
from local_repos import repository


@pytest.fixture
def work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with a tracked document and a downloaded artifact."""
    repository(tmp_path, {"docs/api.json": "{}"})
    for name, text in {"dist/a.tgz": "a", "b.txt": "b", "b.txt.sha256": "stale"}.items():
        path = tmp_path / "release-attach" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def published(work: Path) -> list[str]:
    """Return the names in the output folder."""
    return sorted(path.name for path in (work / "release-out").glob("*"))


def test_every_file_gets_a_new_checksum(work: Path) -> None:
    """A checksum from the artifact is not trusted."""
    assert rf.main(["artifact"]) == 0
    assert published(work) == ["a.tgz", "a.tgz.sha256", "b.txt", "b.txt.sha256"]
    assert (work / "release-out/b.txt.sha256").read_text() == f"{hashlib.sha256(b'b').hexdigest()}  b.txt\n"


@pytest.mark.parametrize("names", ["dist/a.tgz", "  a.tgz  \n# a comment\n\n"])
def test_a_name_selects_by_path_or_file_name(work: Path, names: str) -> None:
    """The rest of the artifact stays out."""
    assert rf.main(["artifact", "--names", names]) == 0
    assert published(work) == ["a.tgz", "a.tgz.sha256"]


def test_static_files_and_generated_files(work: Path) -> None:
    """They join the files that are there."""
    (work / "sbom.json").write_text("s")
    assert rf.main(["static", "--names", "docs/api.json", "--extra", "sbom.json"]) == 0
    assert published(work) == ["api.json", "api.json.sha256", "sbom.json", "sbom.json.sha256"]


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["artifact", "--names", "a.tgz\nmissing.txt"], "missing.txt is not in the release artifact"),
        (["artifact", "--folder", "nowhere"], "the release has no files"),
        (["artifact", "--folder", "nowhere", "--names", "x"], "x is not in the release artifact"),
        (["static", "--names", "b.txt"], "b.txt is not a tracked file"),
        (["static"], "the release has no files"),
        (["static", "--extra", "release-attach/b.txt", "release-attach/b.txt"], "duplicate file name b.txt"),
    ],
)
def test_a_wrong_selection_fails(
    work: Path, capsys: pytest.CaptureFixture[str], arguments: list[str], message: str
) -> None:
    """The message names the file."""
    assert work.is_dir()
    assert rf.main(arguments) == 1
    assert f"::error::{message}" in capsys.readouterr().out


def test_a_deleted_tracked_file_fails(work: Path) -> None:
    """The index still lists it."""
    (work / "docs/api.json").unlink()
    assert rf.main(["static", "--names", "docs/api.json"]) == 1
