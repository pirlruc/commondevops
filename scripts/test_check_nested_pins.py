"""Tests for the nested pin check (CI-070).

A pin inside a reusable workflow reaches a caller only through the repository in
the middle. The check has to name an old pin at once, and to fail only after the
number of days that this repository allows for its own release.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import check_nested_pins as cnp
import pytest

NEW, OLD, LOOSE = "a" * 40, "b" * 40, "c" * 40
REPO = "org/tools"


def github(age: int, subjects: list[str]) -> Any:
    """Return a stand-in for ``gh`` with releases 1.0.0 and 1.1.0."""
    published = (datetime.now(UTC) - timedelta(days=age)).isoformat()
    answers = {
        "releases/latest": {"tag_name": "1.1.0", "published_at": published},
        "tags?": [[{"name": "1.1.0", "commit": {"sha": NEW}}], [{"name": "1.0.0", "commit": {"sha": OLD}}]],
        "compare/": {"commits": [{"commit": {"message": f"{item}\n\nbody"}} for item in subjects]},
    }

    def call(command: list[str], **_: object) -> str:
        return json.dumps(next(value for key, value in answers.items() if key in command[-1]))

    return call


def check(tmp_path: Path, sha: str, *args: str, ref: str | None = None) -> int:
    """Run the check on one workflow that calls the repository."""
    folder = tmp_path / ".github" / "workflows"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ci.yml").write_text(
        f"env:\n  scripts_ref: {LOOSE}\n"
        "jobs:\n"
        f"  a:\n    uses: {REPO}/.github/workflows/x.yml@{sha} # 1.0.0\n"
        f"    with:\n      scripts_ref: {ref or sha}\n"
        f"  b:\n    uses: other/repo/.github/workflows/y.yml@{LOOSE}\n"
    )
    return cnp.main([str(tmp_path), "--repos", REPO, *args])


@pytest.mark.parametrize(("age", "code"), [(14, 0), (15, 1)])
def test_an_old_pin_fails_after_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], age: int, code: int
) -> None:
    """One release behind is reported at once and fails later."""
    monkeypatch.setattr(subprocess, "check_output", github(age, ["feat: x", "fix(scan): y"]))
    assert check(tmp_path, OLD) == code
    assert f"is 1.0.0. 1.1.0 is {age} days old, with 1 fixes, such as 'fix(scan): y'" in capsys.readouterr().out


def test_the_limit_is_an_option(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The caller sets the number of days."""
    monkeypatch.setattr(subprocess, "check_output", github(3, ["docs: z"]))
    assert check(tmp_path, OLD, "--max-days", "2") == 1
    assert "without a fix" in capsys.readouterr().out


def test_a_current_pin_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The newest release has no age limit."""
    monkeypatch.setattr(subprocess, "check_output", github(99, []))
    assert check(tmp_path, NEW) == 0


def test_a_scripts_ref_is_a_pin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """A commit without a tag fails, also in scripts_ref only."""
    monkeypatch.setattr(subprocess, "check_output", github(1, []))
    assert check(tmp_path, NEW, ref=LOOSE) == 1
    assert "has no release tag" in capsys.readouterr().out


def test_nothing_to_compare_fails(tmp_path: Path) -> None:
    """A missing folder and a repository that is not pinned are errors."""
    assert cnp.main([str(tmp_path), "--repos", REPO]) == 1
    folder = tmp_path / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "ci.yml").write_text("on: push\n")
    assert cnp.main([str(tmp_path), "--repos", REPO]) == 1


def test_a_pin_belongs_to_its_job() -> None:
    """A local job does not take the repository of the job above, and a comment is no pin."""
    text = (
        "on: push\n"
        "jobs:\n"
        "  a:\n"
        f"    with:\n      scripts_ref: '{NEW}'\n"
        f"    uses: {REPO}/.github/workflows/x.yml@{NEW} # 1.1.0\n"
        "  b:\n"
        "    uses: ./.github/workflows/y.yml\n"
        f"    with:\n      scripts_ref: {OLD}\n"
        f"    # uses: other/repo/.github/workflows/y.yml@{LOOSE}\n"
        "  c:\n"
        "    runs-on: x\n"
        "    steps:\n"
        f"      - uses: org/actions/.github/actions/z@{OLD}\n"
        "      - run: echo\n"
    )
    assert cnp.pins_in(text) == {(REPO, NEW), ("org/actions", OLD)}


def test_a_workflow_that_is_not_yaml_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A file that cannot be read has pins that nothing compares (CI-035)."""
    folder = tmp_path / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "ci.yml").write_text("jobs: [\n")
    assert cnp.main([str(tmp_path), "--repos", REPO]) == 1
    assert "ci.yml" in capsys.readouterr().err
