"""The local checkout has the files that CI would have, and no others.

Two faults reached a release because a check ran where every file exists. The
sparse list and the empty submodule folder are therefore reproduced exactly.
Uncommitted files are part of the clone, because a local run comes before the
commit that CI will see.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from local_repos import CHECKOUT, commit, execute, repository, write
from ops_local_checkout import Places, checkout
from ops_local_job import Result


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A caller with one changed and one new file, and a tool repository."""
    repository(tmp_path / "tools", {"scripts/a.sh": "echo tool\n", "scripts/b.sh": "x\n"})
    repository(tmp_path / "caller", {"kept.txt": "old\n", "gone.txt": "x\n"})
    write(tmp_path / "caller", {"kept.txt": "changed\n", "new.txt": "n\n"})
    (tmp_path / "caller" / "gone.txt").unlink()
    return tmp_path


def test_uncommitted_files_are_checked(caller: Path) -> None:
    """The clone has the working tree, committed, so a history scan reads it."""
    script = "cat kept.txt new.txt; test ! -e gone.txt; test -z \"$(git status --porcelain)\"; git rev-parse origin/main"
    result = execute(caller, {"uses": CHECKOUT}, {"run": script})
    assert not result.failed, result.log
    assert "changed\nn" in result.log


def test_a_clean_caller_keeps_its_history(tmp_path: Path) -> None:
    """HEAD~1 is the same commit as in CI."""
    sha = repository(tmp_path / "caller", {"a.txt": "a\n"})
    result = execute(tmp_path, {"uses": CHECKOUT}, {"run": "git rev-parse HEAD"})
    assert sha in result.log


def test_only_the_sparse_files_of_the_tools_exist(caller: Path) -> None:
    """A step that needs a file outside the sparse list fails here as in CI."""
    tools = {"repository": "pirlruc/commondevops", "path": "_tools", "sparse-checkout": "scripts/a.sh\n"}
    result = execute(caller, {"uses": CHECKOUT, "with": tools}, {"run": "sh _tools/scripts/a.sh; ls _tools/scripts"})
    assert "tool\na.sh\n    success" in result.log
    assert execute_again(caller, tools).failed


def test_a_folder_in_the_sparse_list_copies_its_files(caller: Path) -> None:
    """The cone mode of git takes folder names."""
    tools = {"repository": "pirlruc/commondevops", "path": "_tools", "sparse-checkout": "scripts"}
    result = execute(caller, {"uses": CHECKOUT, "with": tools}, {"run": "ls _tools/scripts"})
    assert "a.sh\nb.sh" in result.log


def test_a_named_source_is_copied_from_its_folder(caller: Path) -> None:
    """Without a name, another repository has to be a submodule."""
    places = Places(caller, caller, caller, caller, caller, {"o/source": caller / "tools"})
    step = {"uses": CHECKOUT, "with": {"repository": "o/source", "path": "_s", "sparse-checkout": "scripts/a.sh"}}
    checkout(step, places, caller / "job", {"github": {"repository": "o/caller"}})
    assert (caller / "job/_s/scripts/a.sh").read_text() == "echo tool\n"


def execute_again(tmp_path: Path, tools: dict[str, str]) -> Result:
    """Run a second job in its own folder, with a file that is not in the list."""
    (tmp_path / "work").rename(tmp_path / "first")
    return execute(tmp_path, {"uses": CHECKOUT, "with": tools}, {"run": "cat _tools/scripts/b.sh"})


def test_a_missing_submodule_is_an_error(caller: Path) -> None:
    """The message says how to initialize it."""
    other = {"repository": "o/guardrails", "path": "docs/guardrails", "ref": "b" * 40}
    result = execute(caller, {"uses": CHECKOUT, "with": other})
    assert result.failed
    assert "git submodule update --init docs/guardrails" in result.log


def test_a_submodule_is_copied_at_the_pinned_commit(caller: Path) -> None:
    """The clone keeps the pin, and the step fills the folder."""
    root = caller / "caller"
    sha = repository(root / "docs" / "guardrails", {"rules.yml": "a: 1\n"})
    commit(root)
    show = {"id": "pin", "run": 'echo "sha=$(git rev-parse HEAD:docs/guardrails)" >> "$GITHUB_OUTPUT"'}
    other = {"repository": "o/guardrails", "path": "docs/guardrails", "ref": "${{ steps.pin.outputs.sha }}"}
    result = execute(caller, {"uses": CHECKOUT}, show, {"uses": CHECKOUT, "with": other}, {"run": "cat docs/guardrails/*"})
    assert not result.failed, result.log
    assert "a: 1" in result.log
    assert len(sha) == 40


def test_the_caller_can_be_a_sparse_checkout(caller: Path) -> None:
    """A repository can read its own scripts from a second checkout."""
    own = {"repository": "o/caller", "path": "tool", "sparse-checkout": "new.txt"}
    assert "n\n" in execute(caller, {"uses": CHECKOUT, "with": own}, {"run": "cat tool/*"}).log
