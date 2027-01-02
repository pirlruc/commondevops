"""The fixture set of the canonical link linter (DOC-LINT-001).

Copied from github-scaffold 1.25.4 tests/test_doc_links.py, without the template
copy that only the scaffold builds.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


def load_lint() -> object:
    """Import ``lint-doc-links.py``, which a plain import cannot name."""
    script = Path(__file__).with_name("lint-doc-links.py")
    spec = importlib.util.spec_from_file_location("lint_doc_links_script", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def lint(args: list[str]) -> int:
    """Run the linter."""
    return load_lint().main(args)


def write(path: Path, text: str) -> None:
    """Write a file and its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# Each fixture: files to write, extra arguments, and the exit code of the linter.
FIXTURES: dict[str, tuple[dict[str, str], list[str], int]] = {
    "a markdown link resolves from its own folder": (
        {"docs/a.md": "[x](docs/b.md)\n", "docs/b.md": "x\n"},
        [],
        1,
    ),
    "a rule falls back to the root": (
        {"rules/r.mdc": "[x](docs/b.md)\n", "docs/b.md": "x\n"},
        [],
        0,
    ),
    "a rule does not fall back for ./": (
        {"rules/r.mdc": "[x](./docs/b.md)\n", "docs/b.md": "x\n"},
        [],
        1,
    ),
    "build and checkout trees are skipped": (
        {
            "README.md": "x\n",
            **{
                f"{name}/x.md": "[x](gone.md)\n"
                for name in (
                    ".stryker-tmp",
                    "coverage",
                    "dist",
                    "playwright-report",
                    "test-results",
                    ".devops",
                    ".nodedevops",
                    ".rustdevops",
                    ".androiddevops",
                    "_commondevops",
                )
            },
        },
        [],
        0,
    ),
    "an excluded folder and file are skipped": (
        {"README.md": "x\n", "legacy/a.md": "[x](gone.md)\n", "old.md": "[x](gone.md)\n"},
        ["--exclude", "legacy", "--exclude", "old.md"],
        0,
    ),
    "an exclude names only what it names": (
        {"README.md": "x\n", "legacy2/a.md": "[x](gone.md)\n"},
        ["--exclude", "legacy"],
        1,
    ),
}


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_each_fixture_of_the_canonical_linter(tmp_path: Path, name: str) -> None:
    files, extra, expected = FIXTURES[name]
    for rel, text in files.items():
        write(tmp_path / rel, text)
    args = ["--root", str(tmp_path), *extra]
    assert lint(args) == expected
