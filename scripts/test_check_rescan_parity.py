"""Tests for check_rescan_parity: a rescan uses the scan rules of its build."""

from __future__ import annotations

import json
from pathlib import Path

import check_rescan_parity as crp
import pytest

PIPELINE_USES = "o/containerdevops/.github/workflows/container-image-pipeline.yml@abc"


def _build(name: str = "ci-tool", **inputs: str) -> dict[str, object]:
    """Return a workflow with one image build.

    Args:
        name (str): The image name.
        **inputs (str): Extra inputs of the pipeline call.

    Returns:
        dict[str, object]: The parsed workflow.
    """
    return {"jobs": {"image": {"uses": PIPELINE_USES, "with": {"image_name": name, **inputs}}}}


def _security(*entries: object) -> dict[str, object]:
    """Return a workflow with one orchestrator call holding rescan entries.

    Args:
        *entries (object): The rescan entries.

    Returns:
        dict[str, object]: The parsed workflow.
    """
    return {"jobs": {"security": {"uses": "./orchestrator.yml", "with": {"rescans": json.dumps(list(entries))}}}}


def _entry(**fields: object) -> dict[str, object]:
    """Return a rescan entry for ghcr.io/o/ci-tool.

    Args:
        **fields (object): Fields to set or override.

    Returns:
        dict[str, object]: The entry.
    """
    return {"release_image": "ghcr.io/o/ci-tool", "ignorefile": "docker/.trivyignore.yaml", **fields}


BUILD = _build(ignorefile="docker/.trivyignore.yaml", dockle_ignore="A B", dockle_accept_files="settings.py")


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("ghcr.io/o/ci-lint", "ci-lint"),
        ("ghcr.io/o/ci-lint:1.0", "ci-lint"),
        ("ghcr.io/o/ci-lint:1.0@sha256:ab", "ci-lint"),
        ("ci-lint", "ci-lint"),
    ],
)
def test_image_name_strips_registry_tag_and_digest(reference: str, expected: str) -> None:
    """The image name is the last path segment without tag or digest.

    Args:
        reference (str): The reference.
        expected (str): The name.
    """
    assert crp.image_name(reference) == expected


def test_matching_entry_passes() -> None:
    """An entry with the same ignore file and dockle names passes, in any order."""
    entry = _entry(run_dockle=True, dockle_ignore="B A", dockle_accept_files="settings.py")
    assert crp.check({"b.yml": BUILD, "s.yml": _security(entry)}) == ([], 1)


def test_missing_dockle_exemption_is_reported_with_variant() -> None:
    """The defect that turned a weekly rescan red: the build exempts, the rescan does not."""
    entry = _entry(run_dockle=True, tag_suffix="-alpine", dockle_ignore="A")
    problems, compared = crp.check({"b.yml": BUILD, "s.yml": _security(entry)})
    assert compared == 1
    assert problems == [
        "s.yml: rescan of ci-tool-alpine: dockle_ignore differs from the build in b.yml (missing: B; extra: -)",
        "s.yml: rescan of ci-tool-alpine: dockle_accept_files differs from the build in b.yml (missing: settings.py; extra: -)",
    ]


def test_extra_dockle_exemption_is_reported() -> None:
    """A rescan may not exempt more than the build did."""
    entry = _entry(run_dockle=True, dockle_ignore="A B C", dockle_accept_files="settings.py")
    problems, _ = crp.check({"b.yml": BUILD, "s.yml": _security(entry)})
    assert problems == ["s.yml: rescan of ci-tool: dockle_ignore differs from the build in b.yml (missing: -; extra: C)"]


def test_dockle_is_not_compared_when_the_rescan_does_not_run_it() -> None:
    """Without run_dockle only the ignore file is compared."""
    assert crp.check({"b.yml": BUILD, "s.yml": _security(_entry())}) == ([], 1)


def test_different_ignorefile_is_reported() -> None:
    """The rescan and the build read the same Trivy ignore file."""
    problems, _ = crp.check({"b.yml": BUILD, "s.yml": _security(_entry(ignorefile="none"))})
    assert problems == [
        "s.yml: rescan of ci-tool uses ignorefile 'none', the build in b.yml uses 'docker/.trivyignore.yaml'"
    ]


def test_image_key_is_accepted() -> None:
    """An entry may name its image with image instead of release_image."""
    entry = {"image": "ghcr.io/o/ci-tool:1@sha256:ab", "ignorefile": "docker/.trivyignore.yaml"}
    assert crp.check({"b.yml": BUILD, "s.yml": _security(entry)}) == ([], 1)


def test_entry_for_an_image_built_elsewhere_is_not_compared(capsys: pytest.CaptureFixture[str]) -> None:
    """An image without a build here is named in a notice and not counted.

    Args:
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    entry = {"release_image": "ghcr.io/o/other"}
    assert crp.check({"b.yml": BUILD, "s.yml": _security(entry)}) == ([], 0)
    assert "other is not built here" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "s.yml: rescans is not JSON (Expecting value)"),
        ('{"a": 1}', "s.yml: rescans is not a JSON array"),
        ('[{"pkg_types": "library"}]', "s.yml: a rescans entry names no release_image or image"),
        ('["ghcr.io/o/ci-tool"]', "s.yml: a rescans entry names no release_image or image"),
    ],
)
def test_unreadable_rescans_are_reported(text: str, message: str) -> None:
    """Rescans that cannot be read fail instead of being skipped (CI-035).

    Args:
        text (str): The rescans input.
        message (str): The expected problem.
    """
    document = {"jobs": {"security": {"with": {"rescans": text}}}}
    assert crp.check({"s.yml": document}) == ([message], 0)


def test_expression_in_a_build_rule_is_reported() -> None:
    """A rule set by an expression cannot be compared, so it fails."""
    build = _build(ignorefile="docker/.trivyignore.yaml", dockle_ignore="${{ inputs.x }}")
    problems, _ = crp.check({"b.yml": build, "s.yml": _security(_entry())})
    assert problems == ["b.yml: the build sets a scan rule with an expression, which cannot be compared"]


@pytest.mark.parametrize(
    "document",
    [
        None,
        [],
        {"jobs": []},
        {"jobs": {"a": "text", "b": {"uses": PIPELINE_USES}}},
        {"jobs": {"a": {"uses": PIPELINE_USES, "with": "text"}}},
        {"jobs": {"a": {"uses": "o/r/.github/workflows/other.yml@x", "with": {"image_name": "x"}}}},
    ],
)
def test_documents_without_builds_or_rescans_yield_nothing(document: object) -> None:
    """Files that are not workflows, or jobs that are not builds, add nothing.

    Args:
        document (object): A parsed file.
    """
    assert crp.check({"x.yml": document}) == ([], 0)


def _write(directory: Path, name: str, document: object) -> None:
    """Write a workflow as JSON, which is valid YAML.

    Args:
        directory (Path): The workflows directory.
        name (str): The file name.
        document (object): The workflow.
    """
    (directory / name).write_text(json.dumps(document), encoding="utf-8")


def test_main_passes_and_counts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Matching entries exit 0 with a count; other files are not read.

    Args:
        tmp_path (Path): Temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    _write(tmp_path, "build.yml", BUILD)
    _write(tmp_path, "security.yaml", _security(_entry()))
    (tmp_path / "notes.txt").write_text("not: [yaml", encoding="utf-8")
    assert crp.main([str(tmp_path)]) == 0
    assert "1 entries match" in capsys.readouterr().out


def test_main_fails_on_a_difference(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A difference exits 1 with an error annotation that cites CI-047.

    Args:
        tmp_path (Path): Temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    _write(tmp_path, "build.yml", BUILD)
    _write(tmp_path, "security.yml", _security(_entry(ignorefile="none")))
    assert crp.main([str(tmp_path)]) == 1
    assert "(CI-047)" in capsys.readouterr().out


def test_main_fails_when_nothing_was_compared(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A run that compares nothing fails (CI-035).

    Args:
        tmp_path (Path): Temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    _write(tmp_path, "build.yml", BUILD)
    assert crp.main([str(tmp_path)]) == 1
    assert "CI-035" in capsys.readouterr().out


def test_main_fails_on_a_missing_directory(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A path that is not a directory fails.

    Args:
        tmp_path (Path): Temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    assert crp.main([str(tmp_path / "missing")]) == 1
    assert "is not a directory" in capsys.readouterr().out


def test_main_fails_on_invalid_yaml(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A workflow that is not valid YAML fails.

    Args:
        tmp_path (Path): Temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured output.
    """
    (tmp_path / "bad.yml").write_text("jobs: [unclosed", encoding="utf-8")
    assert crp.main([str(tmp_path)]) == 1
    assert "failed to parse a workflow" in capsys.readouterr().out


DIRECT_USES = "o/containerdevops/.github/workflows/container-build.yml@abc"


def _direct(name: str, **inputs: str) -> dict[str, object]:
    """Return a workflow whose build job calls ``container-build.yml``."""
    return {"jobs": {"build": {"uses": DIRECT_USES, "with": {"image_name": name, **inputs}}}}


def test_a_direct_build_job_is_compared() -> None:
    """A caller need not build through the pipeline; its image name carries a tag."""
    build = _direct("ci-tool:ci", ignorefile="docker/.trivyignore.yaml")
    assert crp.check({"b.yml": build, "s.yml": _security(_entry())}) == ([], 1)
    problems, _ = crp.check({"b.yml": build, "s.yml": _security(_entry(ignorefile="x"))})
    assert len(problems) == 1


def test_a_pipeline_build_wins_over_a_direct_one() -> None:
    """The pipeline publishes the image that a rescan reads, whatever order the files have."""
    local = _direct("ci-tool:ci", ignorefile="other")
    for documents in ({"a.yml": local, "b.yml": BUILD}, {"a.yml": BUILD, "b.yml": local}):
        entry = _entry(run_dockle=True, dockle_ignore="B A", dockle_accept_files="settings.py")
        assert crp.check({**documents, "s.yml": _security(entry)}) == ([], 1)


def test_the_inner_build_call_of_a_pipeline_is_not_a_build() -> None:
    """Its name and rules are the inputs of the pipeline's caller."""
    inner = _direct("${{ inputs.image_name }}:ci", dockle_ignore="${{ inputs.dockle_ignore }}")
    assert crp.check({"p.yml": inner, "s.yml": _security(_entry())}) == ([], 0)


def test_a_build_that_is_never_rescanned_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A direct build without a rescan leaves nothing to compare (CI-035)."""
    (tmp_path / "b.yml").write_text(json.dumps(_direct("ci-tool:ci")), encoding="utf-8")
    assert crp.main([str(tmp_path)]) == 1
    assert "no rescan entry was compared" in capsys.readouterr().out
