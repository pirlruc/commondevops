"""Collect the jobs that a caller workflow starts, through reusable workflows.

The planner follows ``uses`` into this repository at the pinned commit and into
the caller itself, and hands the rendered inputs on. A pin at another commit is
an error, because the run would then show something else than CI.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import yaml
from actions_render import condition, render
from ops_local_job import Job
from ops_local_rules import unsupported
from ops_local_tree import git

TOOLS = "pirlruc/commondevops"
_PINNED = re.compile(r"([\w.-]+/[\w.-]+)/\.github/workflows/([\w.-]+)@([0-9a-f]{40})$")


def load(path: Path) -> dict[Any, Any]:
    """Parse one workflow file."""
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    return parsed if isinstance(parsed, dict) else {}


def call_inputs(workflow: dict[Any, Any], given: dict[str, Any]) -> dict[str, Any]:
    """Return the inputs of a called workflow: its defaults, then the given values."""
    declared = ((workflow.get("on", workflow.get(True)) or {}).get("workflow_call") or {}).get("inputs") or {}
    values = {name: (item or {}).get("default") for name, item in declared.items()}
    if unknown := set(given) - set(values):
        raise ValueError(f"unknown inputs: {', '.join(sorted(unknown))}")
    return {**values, **given}


class Planner:
    """Collect the jobs that a caller workflow starts."""

    def __init__(
        self, root: Path, tools: Path, github: dict[str, Any], sources: Mapping[str, Path] | None = None
    ) -> None:
        """Keep the folders and the ``github`` context.

        Args:
            root: Working tree of the caller.
            tools: Checkout of this repository.
            github: The ``github`` context.
            sources: Other repositories whose reusable workflows are on this machine.
        """
        self.root = root
        self.sources = {TOOLS: tools, **(sources or {})}
        self.github = github
        self.not_run: list[str] = []

    def called(self, uses: str, base: Path) -> tuple[Path, Path] | None:
        """Return the called file and the repository it is in.

        Args:
            uses: Value of ``uses`` in a job.
            base: Repository of the workflow that has the job.

        Returns:
            None for a workflow of another repository.

        Raises:
            ValueError: The pin is not the commit of this checkout.
        """
        if uses.startswith("./"):
            return base / uses, base
        found = _PINNED.fullmatch(uses)
        if not found or found.group(1) not in self.sources:
            return None
        repository, name, sha = found.groups()
        folder = self.sources[repository]
        if sha != git(folder, "rev-parse", "HEAD"):
            raise ValueError(f"{name} is pinned at {sha}, and this checkout is another commit")
        return folder / ".github" / "workflows" / name, folder

    def job_context(self, base: Path) -> dict[str, str]:
        """Return the ``job`` context, which names the repository of the workflow file."""
        for repository, folder in self.sources.items():
            if base == folder:
                return {"workflow_repository": repository, "workflow_sha": git(base, "rev-parse", "HEAD")}
        return {"workflow_repository": self.github["repository"], "workflow_sha": self.github["sha"]}

    def jobs(self, path: Path, base: Path, inputs: dict[str, Any], prefix: str = "") -> Iterator[Job]:
        """Yield each job that can run here. Record the others with a reason.

        Args:
            path: Workflow file.
            base: Repository that holds it.
            inputs: Rendered inputs of the workflow.
            prefix: Names of the calling jobs.
        """
        workflow = load(path)
        contexts = {
            "github": self.github, "inputs": inputs, "secrets": {}, "env": {}, "job": self.job_context(base),
        }
        for name, spec in workflow.get("jobs", {}).items():
            label = f"{prefix}{name}"
            if not spec.get("needs") and not condition(spec.get("if"), contexts):
                continue
            if "uses" in spec:
                yield from self.call(label, spec, base, contexts)
            elif reason := unsupported(spec, contexts):
                self.not_run.append(f"{label}: {reason}")
            else:
                yield Job(label, spec, contexts, workflow.get("env") or {})

    def call(self, label: str, spec: dict[str, Any], base: Path, contexts: dict[str, Any]) -> Iterator[Job]:
        """Yield the jobs of a workflow that a job calls.

        Args:
            label: Name of the calling job.
            spec: The calling job.
            base: Repository that holds it.
            contexts: Expression contexts of its workflow.
        """
        if "strategy" in spec or spec.get("needs"):
            self.not_run.append(f"{label}: needs another job or a matrix")
            return
        target = self.called(spec["uses"], base)
        if target is None:
            self.not_run.append(f"{label}: calls {spec['uses'].split('@')[0]}")
            return
        given = {key: render(value, contexts) for key, value in (spec.get("with") or {}).items()}
        yield from self.jobs(*target, call_inputs(load(target[0]), given), f"{label} / ")
