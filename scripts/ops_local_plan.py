"""Collect the jobs that a caller workflow starts, through reusable workflows.

The planner follows ``uses`` into this repository at the pinned commit and into
the caller itself, and hands the rendered inputs on. A pin at another commit is
an error, because the run would then show something else than CI.

A call with ``needs`` waits. ``release`` hands out its jobs once every job that it
needs ran here.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import yaml
from actions_render import condition, render
from actions_tokens import ExpressionError
from ops_local_action import NO_TOKEN
from ops_local_job import Job, Result
from ops_local_rules import unsupported
from ops_local_tree import git
from ops_local_wait import Waiting, blocked, starts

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
        self.off: list[str] = []
        self.waiting: list[Waiting] = []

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

    def secrets(self, spec: dict[str, Any], contexts: dict[str, Any]) -> dict[str, Any]:
        """Return the secrets that a call passes to the called workflow.

        A local run has no repository secret, but CI has each one that the top
        caller names, so the host's token stands in for it. A called workflow
        only forwards what it got.

        Args:
            spec: The calling job.
            contexts: Expression contexts of its workflow.
        """
        given = spec.get("secrets")
        if not isinstance(given, dict):
            return {}
        stand_in = "" if contexts["called"] else self.github.get("token") or NO_TOKEN
        return {name: render(value, contexts) or stand_in for name, value in given.items()}

    def jobs(
        self, path: Path, base: Path, inputs: dict[str, Any], prefix: str = "",
        secrets: dict[str, Any] | None = None,
    ) -> Iterator[Job]:
        """Yield each job that can run here. Record the others with a reason.

        A job whose condition is false is recorded in ``off``. CI does not run it either.

        Args:
            path: Workflow file.
            base: Repository that holds it.
            inputs: Rendered inputs of the workflow.
            prefix: Names of the calling jobs.
            secrets: Secrets of the call. None for the caller's own workflow.
        """
        workflow = load(path)
        contexts = {
            "github": self.github, "inputs": inputs, "secrets": secrets or {}, "env": {}, "job": self.job_context(base),
            "called": secrets is not None,
        }
        for name, spec in workflow.get("jobs", {}).items():
            label = f"{prefix}{name}"
            if not spec.get("needs") and not condition(spec.get("if"), contexts):
                self.off.append(label)
            elif "uses" in spec:
                yield from self.called_jobs(Waiting(label, prefix, spec, base, contexts))
            elif reason := unsupported(spec, contexts):
                self.not_run.append(f"{label}: {reason}")
            else:
                yield Job(label, spec, contexts, workflow.get("env") or {})

    def called_jobs(self, item: Waiting) -> Iterator[Job]:
        """Yield the jobs of a call, or keep it until the jobs that it needs ran."""
        if item.spec.get("needs") and "strategy" not in item.spec:
            self.waiting.append(item)
        else:
            yield from self.call(item.label, item.spec, item.base, item.contexts)

    def call(self, label: str, spec: dict[str, Any], base: Path, contexts: dict[str, Any]) -> Iterator[Job]:
        """Yield the jobs of a workflow that a job calls.

        Args:
            label: Name of the calling job.
            spec: The calling job.
            base: Repository that holds it.
            contexts: Expression contexts of its workflow.
        """
        if "strategy" in spec:
            self.not_run.append(f"{label}: uses a matrix")
            return
        target = self.called(spec["uses"], base)
        if target is None:
            self.not_run.append(f"{label}: calls {spec['uses'].split('@')[0]}")
            return
        given = {key: render(value, contexts) for key, value in (spec.get("with") or {}).items()}
        inputs = call_inputs(load(target[0]), given)
        yield from self.jobs(*target, inputs, f"{label} / ", self.secrets(spec, contexts))

    def release(self, results: list[Result], left_out: list[str]) -> list[Job]:
        """Return the jobs of each waiting call whose needs all ran here.

        A call stays when it needs another waiting call. The rest is recorded with
        the reason. Call this again after the returned jobs ran.

        Args:
            results: Results so far.
            left_out: Lines of the jobs left out on the command line.
        """
        waiting, self.waiting = self.waiting, []
        labels = {item.label for item in waiting}
        later = [item for item in waiting if labels & set(item.needs().values())]
        # Calls that all wait for each other never start.
        if len(later) < len(waiting):
            self.waiting = later
        gaps = [line.split(":")[0] for line in [*self.not_run, *left_out]]
        jobs: list[Job] = []
        for item in filter(lambda item: item not in self.waiting, waiting):
            if reason := blocked(item, results, gaps, self.off):
                self.not_run.append(f"{item.label}: {reason}")
            else:
                jobs += self._start(item, results)
        return jobs

    def _start(self, item: Waiting, results: list[Result]) -> list[Job]:
        """Return the jobs of a call, unless GitHub skips it too."""
        try:
            contexts = starts(item, results)
        except ExpressionError as error:
            self.not_run.append(f"{item.label}: {error}")
            return []
        if contexts is None:
            self.off.append(item.label)
            return []
        return list(self.call(item.label, item.spec, item.base, contexts))
