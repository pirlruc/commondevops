"""The copies of github-scaffold files name the pin of the submodule (CI-034)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_vendored_copies as cvc


def test_each_scaffold_copy_names_the_pinned_scaffold() -> None:
    """The header is the pin of the submodule, and no module is missing (CI-034)."""
    root = Path(__file__).resolve().parents[1]
    gitlink = subprocess.run(
        ["git", "ls-tree", "HEAD", ".github/scaffold"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split()[2]
    names = ("issues-sync.py", "contract_lock.py", "lint-doc-links.py")
    files = [*(root / "scripts" / name for name in names), *(root / "scripts").glob("*/*.py")]
    copies = {path.relative_to(root).as_posix(): cvc.read_copy(root, path) for path in files}
    assert {name for name, copy in copies.items() if not copy} == set()
    assert {(copy.repository, copy.commit) for copy in copies.values()} == {("pirlruc/github-scaffold", gitlink)}
