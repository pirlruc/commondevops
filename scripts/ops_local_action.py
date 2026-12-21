"""Read a composite action that a job uses.

A step with ``uses: ./path`` runs the steps of ``path/action.yml`` in the
workspace. An action of this repository comes from the tool checkout. The action
sees its own inputs and its own step outputs. An action that is not composite
has no local equivalent.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from actions_render import render, render_all
from ops_local_rules import OWN_ACTIONS

# A local run has no secrets. An action that requires a token gets this text,
# and the local checkout never reads it.
NO_TOKEN = "local-run-has-no-token"


@dataclass
class Action:
    """One composite action with rendered inputs."""

    steps: list[dict[str, Any]]
    inputs: dict[str, str]
    outputs: dict[str, Any]
    path: str


def _inputs(declared: Mapping[str, Any], given: Mapping[str, str], contexts: Mapping[str, Any]) -> dict[str, str]:
    """Return the inputs of an action: its defaults, then the given values."""
    if unknown := set(given) - set(declared):
        raise ValueError(f"unknown inputs: {', '.join(sorted(unknown))}")
    defaults = render_all({name: item.get("default") for name, item in declared.items()}, contexts)
    values = {**defaults, **given}
    return {name: NO_TOKEN if "token" in name and not value else value for name, value in values.items()}


def load_action(step: Mapping[str, Any], workspace: Path, tools: Path, contexts: Mapping[str, Any]) -> Action:
    """Read the action of a step.

    Args:
        step: The step with ``uses``.
        workspace: Workspace of the job.
        tools: Checkout of this repository.
        contexts: Expression contexts of the calling job.

    Raises:
        ValueError: The action is not composite, or an input is missing or unknown.
    """
    name = str(step["uses"]).split("@")[0]
    folder = workspace / name if name.startswith("./") else tools / name.removeprefix(OWN_ACTIONS)
    parsed = yaml.safe_load((folder / "action.yml").read_text(encoding="utf-8"))
    if parsed["runs"].get("using") != "composite":
        raise ValueError(f"{step['uses']} is not a composite action")
    inputs = _inputs(parsed.get("inputs") or {}, render_all(step.get("with"), contexts), contexts)
    return Action(parsed["runs"]["steps"], inputs, parsed.get("outputs") or {}, str(folder))


def outputs_of(action: Action, contexts: Mapping[str, Any]) -> dict[str, Any]:
    """Return the outputs of an action after its steps ran."""
    return {name: render(item["value"], contexts) for name, item in action.outputs.items()}
