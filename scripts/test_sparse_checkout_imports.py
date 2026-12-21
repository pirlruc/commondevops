"""A workflow that checks out scripts by name also checks out what they import (CI-034)."""

from __future__ import annotations

import re
from fnmatch import fnmatch
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent
WORKFLOWS = SCRIPTS.parent / ".github" / "workflows"
BLOCK_RE = re.compile(r"sparse-checkout: \|\n((?: +\S+\n)+)")
IMPORT_RE = re.compile(r"(?m)^(?:from|import) (\w+)")


def imports(name: str) -> set[str]:
    """Return the scripts that one script imports."""
    modules = IMPORT_RE.findall((SCRIPTS / name).read_text(encoding="utf-8"))
    return {f"{module}.py" for module in modules if (SCRIPTS / f"{module}.py").is_file()}


def missing(block: str) -> set[str]:
    """Return the imported scripts that one list of paths leaves out."""
    patterns = re.findall(r"scripts/(\S+\.py)", block)
    given = {path.name for path in SCRIPTS.glob("*.py") for item in patterns if fnmatch(path.name, item)}
    return set().union(*map(imports, given)) - given


def test_an_import_that_is_not_listed_is_reported() -> None:
    """A wildcard lists every script that it matches."""
    assert missing("scripts/check_concurrency_groups.py") == {"concurrency_texts.py"}
    assert missing("scripts/*concurrency_*.py") == set()


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda path: path.stem)
def test_each_named_checkout_is_complete(path: Path) -> None:
    """A missing module fails only in a caller, after the release."""
    assert [missing(block) for block in BLOCK_RE.findall(path.read_text(encoding="utf-8")) if missing(block)] == []
