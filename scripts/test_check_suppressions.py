"""Integration and CLI tests for the suppression diff check."""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

import check_suppressions as sup

TODAY = dt.date(2026, 12, 3)


def j(*parts: str) -> str:
    """Join fragments so this file does not contain a marker."""
    return "".join(parts)


def _git(repo: Path, *args: str) -> None:
    """Run a git subcommand inside ``repo``."""
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _commit(repo: Path, files: dict[str, str], msg: str) -> None:
    """Write ``files`` under ``repo``, stage all changes, and commit."""
    for rel, text in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", msg)


def _repo(tmp_path: Path) -> Path:
    """Create a minimal git repository with a baseline commit."""
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    _commit(
        tmp_path,
        {"docs/guardrail-deviations.yml": "deviations: []\n", "a.py": "x = 1\n"},
        "init",
    )
    return tmp_path


def test_evaluate_and_main(tmp_path: Path, capsys: object) -> None:
    """The CLI fails on a new noqa and passes on a clean diff."""
    repo = _repo(tmp_path)
    assert sup.evaluate(repo, "HEAD") == ([], [])
    assert sup.main(["--base", "HEAD", "--root", str(repo)]) == 0
    _commit(repo, {"a.py": j("x = 1  # ", "noqa") + "\n"}, "silence")
    assert sup.main(["--base", "HEAD~1", "--root", str(repo)]) == 1
    assert j("no", "qa") in capsys.readouterr().err
    assert sup.main(["--base", "not-a-ref", "--root", str(repo)]) == 1


def test_evaluate_threshold_deviation_and_advisory(tmp_path: Path) -> None:
    """A lowering, a gap, and a dropped assertion are all reported."""
    repo = _repo(tmp_path)
    _commit(
        repo,
        {
            "python.profile.thresholds.yml": "statement_coverage: 95\n",
            "tests/test_a.py": "assert one\nassert two\n",
        },
        "gates",
    )
    _commit(
        repo,
        {
            "python.profile.thresholds.yml": "statement_coverage: 90\n",
            "docs/guardrail-deviations.yml": "deviations:\n  - id: CPP-TEST-003\n",
            "tests/test_a.py": "assert one\n",
        },
        "lower",
    )
    problems, advisories = sup.evaluate(repo, "HEAD~1", today=TODAY)
    assert any("lowered" in item for item in problems)
    assert any("CPP-TEST-003" in item for item in problems)
    assert advisories
    assert sup.main(["--base", "HEAD~1", "--root", str(repo)]) == 1


def test_module_entrypoint_and_missing_deviations(tmp_path: Path) -> None:
    """Running as a script passes clean diffs and fails markers without a YAML file."""
    repo = _repo(tmp_path)
    result = subprocess.run(
        ["python3", str(Path(sup.__file__)), "--base", "HEAD", "--root", str(repo)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "passed" in result.stdout
    (repo / "docs" / "guardrail-deviations.yml").unlink()
    _commit(repo, {"a.py": j("x = 1  # ", "noqa") + "\n"}, "silence")
    problems, _advisories = sup.evaluate(repo, "HEAD~1", today=TODAY)
    assert problems
