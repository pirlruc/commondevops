"""The command line of the local runner.

These tests start the real command on a small caller and a small tool
repository. Only the Python lookup and the cache folder are replaced, so the
result does not depend on the machine.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
import run_ops_local as rol
from local_workflows import caller_file, create
from ops_local_checkout import Places


@pytest.fixture
def repos(tmp_path: Path) -> tuple[Path, Path, str]:
    """A caller, the tool repository, and the pinned commit."""
    return create(tmp_path)


def start(repos: tuple[Path, Path, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *args: str) -> int:
    """Run the command line on the caller."""
    root, tools, _ = repos
    monkeypatch.setattr(rol, "HERE", tools)
    monkeypatch.setattr(rol, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(rol, "python_folder", lambda _: Path("/usr/bin"))
    return rol.main([".github/workflows/ci.yml", "--root", str(root), *args])


def test_the_command_reports_success_and_gaps(
    repos: tuple[Path, Path, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The workspace is removed at the end."""
    assert start(repos, monkeypatch, tmp_path, "--verbose") == 0
    out = capsys.readouterr().out
    expected = (
        "ok: ops / say", "===== ops / say", "mac: needs another runner", "ops / quiet: its condition is false",
        "after: needs ops, which did not run here in full", "1 jobs ran, 0 failed",
    )
    assert [text for text in expected if text not in out] == []
    assert not list((tmp_path / "cache").glob("run-*"))


def test_a_failed_job_and_an_empty_run_fail(
    repos: tuple[Path, Path, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A run that checked nothing is not a pass."""
    assert start(repos, monkeypatch, tmp_path, "--skip", "say") == 1
    assert start(repos, monkeypatch, tmp_path, "--only", "typo") == 1
    assert "ops / say: left out on the command line" in capsys.readouterr().out
    root, _, sha = repos
    (root / ".github/workflows/ci.yml").write_text(caller_file(sha, "bye"))
    assert start(repos, monkeypatch, tmp_path) == 1
    assert "FAILED: ops / say" in capsys.readouterr().out


def test_versions_and_python(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """Docker can be absent. A missing interpreter is installed by uv once."""
    calls: list[str] = []

    def fake(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        calls.append(command[2] if command[0] == "uv" else command[0])
        code = int(calls.count("find") == 1 and "install" not in calls)
        return subprocess.CompletedProcess(command, code, stdout="/py/bin/python3.13\n")

    monkeypatch.setattr(rol.subprocess, "run", fake)
    assert rol.python_folder(tmp_path) == Path("/py/bin")
    assert calls == ["find", "install", "find"]
    rol.print_versions()
    monkeypatch.setattr(rol.subprocess, "run", lambda *_, **__: (_ for _ in ()).throw(FileNotFoundError()))
    rol.print_versions()
    assert "docker is not on PATH" in capsys.readouterr().out


def test_places_are_separate_per_job(tmp_path: Path) -> None:
    """Two jobs cannot share a home, because both can install tools."""
    shared = Places(tmp_path, tmp_path, tmp_path / "w", tmp_path / "h", tmp_path)
    assert rol.execute([], shared, 1) == []


@pytest.mark.parametrize("pins", [[], ["a" * 40, "b" * 40]])
def test_the_bootstrap_needs_one_pin(tmp_path: Path, pins: list[str]) -> None:
    """Two pins would run two versions of the same gate."""
    lines = [f"    uses: pirlruc/commondevops/.github/workflows/x.yml@{pin} # v1" for pin in pins]
    (tmp_path / "ci.yml").write_text("\n".join(lines))
    script = Path(rol.__file__).with_name("run-ops-local.sh")
    result = subprocess.run(["sh", script, tmp_path / "ci.yml"], capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert "exactly one commit" in result.stderr
