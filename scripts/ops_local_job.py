"""Run the steps of one workflow job on this machine.

Each job has its own workspace and its own home, so parallel jobs do not share
an installed tool. The home is kept between runs and works as a tool cache.
Conditions, outcomes, outputs, and ``continue-on-error`` follow Actions.
"""

from __future__ import annotations

import os
import subprocess
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from actions_expr import text_of
from actions_render import condition, render, render_all
from ops_local_action import load_action, outputs_of
from ops_local_checkout import Places, checkout
from ops_local_rules import CHECKOUT, IGNORED, OWN_ACTIONS, check_upload, parse_file

_SYSTEM = ("apt-get ", "sudo ", "docker login")
_SHELLS = {"sh": ["sh", "-e"], "bash": ["bash", "--noprofile", "--norc", "-eo", "pipefail"]}


@dataclass
class Job:
    """One job with its rendered inputs."""

    name: str
    spec: dict[str, Any]
    contexts: dict[str, Any]
    workflow_env: dict[str, Any] = field(default_factory=dict)


@dataclass
class Result:
    """Outcome of a job."""

    name: str
    failed: bool = False
    log: str = ""
    outputs: dict[str, str] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)


class JobRun:
    """State of one job while its steps run."""

    def __init__(self, job: Job, places: Places) -> None:
        """Create the workspace of the job."""
        self.job = job
        self.places = places
        self.workspace = places.work / "ws"
        self.workspace.mkdir(parents=True)
        self.result = Result(job.name)
        self.lines: list[str] = []
        self.steps: dict[str, Any] = {}
        self.contexts = {**job.contexts, "steps": self.steps}
        self.contexts["github"] = {**job.contexts["github"], "workspace": str(self.workspace)}
        self.env = self._base_env()

    def _base_env(self) -> dict[str, str]:
        """Return the environment that every step starts with."""
        places = self.places
        cache = places.home.parent
        github = self.contexts["github"]
        env = {
            **{key: value for key, value in os.environ.items() if not key.startswith(("PYTHON", "VIRTUAL_ENV"))},
            "HOME": str(places.home),
            "PATH": f"{places.python}{os.pathsep}{os.environ['PATH']}",
            "DOCKER_CONFIG": os.environ.get("DOCKER_CONFIG", f"{Path.home()}/.docker"),
            "PIP_CACHE_DIR": f"{cache}/pip",
            "npm_config_cache": f"{cache}/npm",
            "CI": "true",
            "GITHUB_ACTIONS": "true",
            "GITHUB_WORKSPACE": str(self.workspace),
            "GITHUB_REPOSITORY": github["repository"],
            "GITHUB_SHA": github["sha"],
            "RUNNER_TEMP": str(places.work),
        }
        places.home.mkdir(parents=True, exist_ok=True)
        self.contexts["env"] = {}
        for source in (self.job.workflow_env, self.job.spec.get("env") or {}):
            rendered = render_all(source, self.contexts)
            self.contexts["env"].update(rendered)
            env.update(rendered)
        return env

    def shell(self, step: dict[str, Any]) -> tuple[list[str], Path]:
        """Return the shell command and the directory of a step."""
        defaults = (self.job.spec.get("defaults") or {}).get("run") or {}
        name = step.get("shell") or defaults.get("shell") or ("sh" if "container" in self.job.spec else "bash")
        folder = step.get("working-directory") or defaults.get("working-directory") or "."
        return _SHELLS[name], self.workspace / text_of(render(folder, self.contexts))

    def script(self, step: dict[str, Any]) -> tuple[int, dict[str, str]]:
        """Run one script and read the files it wrote for later steps.

        Args:
            step: The parsed step.

        Returns:
            The exit code and the step outputs.
        """
        files = {key: self.places.work / f"{key}-{uuid.uuid4().hex}" for key in ("output", "env", "path", "step_summary")}
        for path in files.values():
            path.touch()
        env = {**self.env, **{f"GITHUB_{key.upper()}": str(path) for key, path in files.items()}}
        env |= render_all(step.get("env"), self.contexts)
        source = self.places.work / "step.sh"
        source.write_text(text_of(render(step["run"], self.contexts)))
        command, folder = self.shell(step)
        done = subprocess.run(
            [*command, str(source)],
            cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
        )
        self.lines.append(done.stdout.rstrip())
        written = parse_file(files["env"].read_text())
        self.env.update(written)
        self.contexts["env"].update(written)
        for entry in files["path"].read_text().split():
            self.env["PATH"] = f"{entry}{os.pathsep}{self.env['PATH']}"
        return done.returncode, parse_file(files["output"].read_text())

    def wanted(self, step: dict[str, Any], label: str) -> bool:
        """Return whether a step runs. A step that changes the system never does."""
        gated = step.get("if")
        if self.result.failed and "always()" not in str(gated):
            return False
        if not condition(gated, self.contexts):
            return False
        if str(step.get("uses", "")).startswith(IGNORED):
            check_upload(step, self.contexts)
            return False
        if any(word in str(step.get("run", "")) for word in _SYSTEM):
            self.result.skipped.append(f"{label} (changes the system)")
            return False
        return True

    def execute(self, step: dict[str, Any], label: str) -> tuple[int, dict[str, Any]]:
        """Run a script, an action of this repository, or a checkout.

        Args:
            step: The parsed step.
            label: Name for the message.

        Returns:
            The exit code and the outputs.

        Raises:
            ValueError: The action has no local equivalent.
        """
        if "run" in step:
            return self.script(step)
        if step["uses"].startswith(("./", OWN_ACTIONS)):
            return self.composite(step)
        if not step["uses"].startswith(CHECKOUT):
            raise ValueError(f"{label} has no local equivalent")
        checkout(step, self.places, self.workspace, self.contexts)
        return 0, {}

    def step(self, step: dict[str, Any]) -> None:
        """Run one step with the rules of Actions for conditions and outcomes."""
        label = str(step.get("name") or str(step.get("uses", "")).split("@")[0])
        record = self.steps.setdefault(step.get("id", label), {"outputs": {}})
        if not self.wanted(step, label):
            record["outcome"] = "skipped"
            return
        self.lines.append(f"--- {label}")
        code, record["outputs"] = self.execute(step, label)
        record["outcome"] = "failure" if code else "success"
        self.lines.append(f"    {record['outcome']}")
        if code and not render(step.get("continue-on-error", False), self.contexts):
            self.result.failed = True

    def composite(self, step: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Run the steps of an action in the workspace.

        Args:
            step: The step with ``uses``.

        Returns:
            1 when a step of the action failed, and the outputs of the action.
        """
        action = load_action(step, self.workspace, self.places.tools, self.contexts)
        outer = self.contexts, self.steps, self.result.failed
        self.steps, self.result.failed = {}, False
        github = {**self.contexts["github"], "action_path": action.path}
        self.contexts = {**self.contexts, "github": github, "inputs": action.inputs, "steps": self.steps}
        self.env["GITHUB_ACTION_PATH"] = action.path
        try:
            for inner in action.steps:
                self.step(inner)
            return int(self.result.failed), outputs_of(action, self.contexts)
        finally:
            self.contexts, self.steps, self.result.failed = outer
            del self.env["GITHUB_ACTION_PATH"]

    def run(self) -> Result:
        """Run every step and return the result."""
        try:
            for step in self.job.spec["steps"]:
                self.step(step)
            self.result.outputs = render_all(self.job.spec.get("outputs"), self.contexts)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
            self.result.failed = True
            self.lines.append(f"error: {error!r}")
        self.result.log = "\n".join(line for line in self.lines if line)
        return self.result
