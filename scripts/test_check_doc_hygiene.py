"""Tests for the documentation hygiene check."""

from __future__ import annotations

from pathlib import Path

import check_doc_hygiene as hygiene
import pytest


def _write(root: Path, rel: str, text: str) -> None:
    """Create parent directories and write UTF-8 text to ``root / rel``."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_parse_csv_drops_empty() -> None:
    """Empty fields are dropped."""
    assert hygiene.parse_csv("a, b,,c") == ["a", "b", "c"]
    assert hygiene.parse_csv("") == []


@pytest.mark.parametrize(
    ("rel", "expected"),
    [
        ("docs/guardrails", True),
        ("docs/guardrails/ci/guardrails.md", True),
        ("docs/guardrails-extra/note.md", False),
        ("docs/CHANGELOG.md", True),
        ("notes/a.md", True),
        ("README.md", False),
    ],
)
def test_path_excluded_prefix_basename_and_glob(rel: str, expected: bool) -> None:
    """Exclude patterns cover a tree, a basename, and a glob."""
    patterns = ["docs/guardrails/**", "CHANGELOG.md", "notes/*.md"]
    assert hygiene.path_excluded(rel, patterns) is expected


@pytest.mark.parametrize(
    ("repo", "allowed", "expected"),
    [
        ("commondevops", ["pirlruc/*devops", "pirlruc/guardrails"], True),
        ("guardrails", ["pirlruc/*devops", "pirlruc/guardrails"], True),
        ("example-app", ["pirlruc/*devops", "pirlruc/guardrails"], False),
        ("example-app", [], False),
    ],
)
def test_repo_allowed(repo: str, allowed: list[str], expected: bool) -> None:
    """An allow glob matches the owner and the repository."""
    assert hygiene.repo_allowed("pirlruc", repo, allowed) is expected


def test_machine_and_link_hits() -> None:
    """Machine paths and policed links are reported. Other owners are not."""
    text = (
        "see /home/ada/src and /Users/ada/src and ~/Developer\n"
        "https://github.com/other/app https://github.com/pirlruc/example-app\n"
        "https://github.com/pirlruc/commondevops\n"
        "https://github.com/pirlruc/guardrails.git\n"
    )
    assert hygiene.machine_hits(text) == ["/home/ada/", "/Users/ada/", "~/Developer"]
    assert hygiene.machine_hits("no path") == []
    assert hygiene.link_hits(
        text, {"pirlruc"}, ["pirlruc/*devops", "pirlruc/guardrails"]
    ) == ["pirlruc/example-app"]
    assert hygiene.link_hits(text, set(), ["pirlruc/*devops"]) == []


def test_scan_skips_excluded_and_vendored(tmp_path: Path) -> None:
    """Historical files, vendored trees, and non-text files are not scanned."""
    _write(tmp_path, "README.md", "ok\n")
    _write(tmp_path, "CHANGELOG.md", "see /home/ada/src\n")
    _write(tmp_path, "docs/guardrails/ci/guardrails.md", "/home/ada/src\n")
    _write(tmp_path, "node_modules/pkg/README.md", "/home/ada/src\n")
    _write(tmp_path, "blob.bin", "/home/ada/src\n")
    excludes = hygiene.parse_csv(hygiene.DEFAULT_EXCLUDES)
    assert hygiene.scan(tmp_path, {"pirlruc"}, [], excludes) == []


def test_scan_reports_a_living_link(tmp_path: Path) -> None:
    """A living markdown link to a policed repository fails."""
    _write(tmp_path, "docs/guide.md", "https://github.com/pirlruc/example-app\n")
    findings = hygiene.scan(tmp_path, {"pirlruc"}, ["pirlruc/guardrails"], [])
    assert findings == ["docs/guide.md: link outside allowlist pirlruc/example-app"]


def test_main_ok_and_fail(tmp_path: Path, capsys: object) -> None:
    """The CLI exits 0 on a clean tree and 1 when a path is machine-local."""
    _write(tmp_path, "README.md", "generic\n")
    assert hygiene.main(["--root", str(tmp_path), "--owners", "pirlruc"]) == 0
    _write(tmp_path, "docs/note.md", "checkout ~/Developer\n")
    assert hygiene.main(["--root", str(tmp_path), "--exclude", ""]) == 1
    captured = capsys.readouterr()
    assert "doc hygiene check ok" in captured.out
    assert "machine-local path" in captured.err
