"""Tests for workflow permissions discovery, CLI exit codes, and parse errors."""

from __future__ import annotations

from pathlib import Path

import check_workflow_permissions as cwp
import pytest
import yaml


def _write(directory: Path, name: str, content: str) -> Path:
    """Write a workflow file under ``directory`` and return its path.

    Args:
        directory (Path): Target directory.
        name (str): Filename to write.
        content (str): UTF-8 YAML content.

    Returns:
        Path: Written file path.
    """
    path = directory / name
    path.write_text(content, encoding="utf-8")
    return path


def test_discover_scans_only_direct_yml_and_yaml_files(tmp_path: Path) -> None:
    """Only direct *.yml and *.yaml files are scanned; subdirectories are ignored.

    Args:
        tmp_path (Path): Pytest temporary directory.
    """
    _write(tmp_path, "a.yml", "permissions: {}\n")
    _write(tmp_path, "b.yaml", "permissions: read-all\n")
    _write(tmp_path, "ignored.txt", "not yaml\n")
    (tmp_path / "subdir.yml").mkdir()
    nested = tmp_path / "nested"
    nested.mkdir()
    _write(nested, "deep.yml", "permissions: write-all\n")

    assert [p.name for p in cwp.discover_workflow_files(tmp_path)] == [
        "a.yml",
        "b.yaml",
    ]


def test_main_exit_zero_and_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Compliant directory exits 0 and prints a one-line ok summary.

    Args:
        tmp_path (Path): Pytest temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    _write(tmp_path, "ci.yml", "name: CI\non: push\npermissions: {}\njobs: {}\n")
    _write(
        tmp_path,
        "release.yaml",
        "name: Rel\non: push\npermissions: read-all\njobs: {}\n",
    )

    rc = cwp.main([str(tmp_path)])
    captured = capsys.readouterr()
    assert (rc, captured.err) == (0, "")
    assert "::error" not in captured.out
    assert "workflow permissions ok (2 workflows checked" in captured.out


def test_main_exit_one_with_annotations_and_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Findings exit 1, emit ::error annotations with line numbers, and summarize.

    Args:
        tmp_path (Path): Pytest temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    _write(tmp_path, "good.yml", "permissions: {}\n")
    bad = _write(
        tmp_path,
        "bad.yaml",
        "name: Bad\non: push\npermissions:\n  contents: read\n  id-token: write\n",
    )

    rc = cwp.main([str(tmp_path)])
    lines = capsys.readouterr().out.strip().splitlines()
    assert (rc, len(lines)) == (1, 2)
    assert lines[0].startswith(f"::error file={bad.as_posix()},line=5::")
    assert "id-token" in lines[0] and "CI-025" in lines[0]
    assert "workflow permissions check failed (1 finding(s) in 2 workflows)" in lines[1]


def test_main_exit_two_on_missing_dir_and_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Missing directory, file target, and CLI usage errors exit with status 2.

    Args:
        tmp_path (Path): Pytest temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    assert cwp.main([str(tmp_path / "does-not-exist")]) == 2
    assert "not found" in capsys.readouterr().err

    not_a_dir = _write(tmp_path, "file.yml", "permissions: {}\n")
    assert cwp.main([str(not_a_dir)]) == 2
    assert "not found" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_info:
        cwp.main([str(tmp_path), "extra-arg"])
    assert exc_info.value.code == 2


def test_main_exit_two_on_unparseable_yaml(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Unparseable YAML prints a line-annotated ::error and exits 2.

    Args:
        tmp_path (Path): Pytest temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    broken = _write(tmp_path, "broken.yml", "name: Broken\npermissions: [unclosed\n")
    rc = cwp.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 2
    assert f"::error file={broken.as_posix()},line=" in out
    assert "failed to parse YAML" in out and "aborted (1 YAML parse error(s)" in out


def test_main_exit_two_on_non_utf8_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Invalid UTF-8 bytes produce a ParseError without a line number and exit 2.

    Args:
        tmp_path (Path): Pytest temporary directory.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
    """
    bad_bytes = tmp_path / "bad.yml"
    bad_bytes.write_bytes(b"\xff\xfe\x00")
    rc = cwp.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 2
    assert f"::error file={bad_bytes.as_posix()}::failed to parse YAML" in out


def test_parse_error_without_problem_mark(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Plain yaml.YAMLError without a problem_mark formats without a line field.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        tmp_path (Path): Pytest temporary directory.
    """
    wf = _write(tmp_path, "err.yml", "permissions: {}\n")

    def _raise_plain(_text: str, *, Loader: object) -> object:
        """Raise a generic YAMLError with no mark."""
        raise yaml.YAMLError("generic yaml error")

    monkeypatch.setattr(yaml, "compose", _raise_plain)
    findings, parse_err = cwp.check_workflow_file(wf)
    assert (findings, parse_err is not None) == ([], True)
    assert parse_err is not None and parse_err.line is None
    assert parse_err.format_annotation() == (
        f"::error file={wf.as_posix()}::failed to parse YAML: generic yaml error"
    )


def test_a_folder_without_workflows_fails(tmp_path: Path) -> None:
    """An empty folder has nothing to check, which is not a pass (CI-035)."""
    assert cwp.main([str(tmp_path)]) == 2
