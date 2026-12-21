"""Do what ``actions/checkout`` does, with the repositories on this machine.

The caller is cloned with its uncommitted files. The tool repository and the
submodules are copied from disk, and only the files of the sparse list exist
afterwards. No token is read.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from actions_render import render_all
from ops_local_tree import clone_with_changes, copy_files, submodule_at


@dataclass
class Places:
    """Folders of a run. ``sources`` are other repositories with reusable workflows."""

    root: Path
    tools: Path
    work: Path
    home: Path
    python: Path
    sources: Mapping[str, Path] = field(default_factory=dict)


def _source(places: Places, repository: str, caller: str, path: str, ref: str) -> Path:
    """Return the folder on this machine that holds a repository.

    Args:
        places: Folders of the run.
        repository: ``owner/name`` that the step asks for.
        caller: ``owner/name`` of the caller.
        path: Target path. Another repository is a submodule of the caller there.
        ref: Commit that the step asks for.

    Returns:
        The folder to copy.
    """
    if repository == "pirlruc/commondevops":
        return places.tools
    if repository in places.sources:
        return places.sources[repository]
    if repository == caller:
        return places.root
    return submodule_at(places.root, path.removeprefix("caller/"), ref)


def checkout(step: Mapping[str, Any], places: Places, workspace: Path, contexts: Mapping[str, Any]) -> None:
    """Create the files of one checkout step.

    Args:
        step: The parsed step.
        places: Folders of the run.
        workspace: Workspace of the job.
        contexts: Expression contexts.

    Raises:
        FileNotFoundError: The repository is not on this machine.
    """
    values = render_all({key: value for key, value in (step.get("with") or {}).items() if key != "token"}, contexts)
    caller = contexts["github"]["repository"]
    repository = values.get("repository") or caller
    path = values.get("path", ".")
    patterns = values.get("sparse-checkout", "").split()
    if repository == caller and not patterns:
        clone_with_changes(places.root, workspace / path)
        return
    copy_files(_source(places, repository, caller, path, values.get("ref", "")), workspace / path, patterns)
