"""Decide which jobs run on this machine, and read what a step wrote.

A job is left out for a stated reason: it needs another runner or another job,
it could change something on GitHub, or it uses an action that only exists
there. Nothing is left out in silence.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import partial
from itertools import takewhile
from operator import ne
from typing import Any

from actions_expr import text_of
from actions_render import render

CHECKOUT = "actions/checkout@"
# Actions with no effect on the result of a check, or with a local equivalent.
IGNORED = ("actions/setup-python@", "actions/setup-node@", "actions/upload-artifact@")


def _foreign_action(steps: list[dict[str, Any]]) -> str:
    """Return the first action that has no local equivalent."""
    actions = (str(step["uses"]) for step in steps if "uses" in step)
    return next((name.split("@")[0] for name in actions if not name.startswith((CHECKOUT, *IGNORED))), "")


def unsupported(spec: Mapping[str, Any], contexts: Mapping[str, Any]) -> str:
    """Return why a job cannot run here, or an empty string.

    Args:
        spec: One parsed job.
        contexts: Expression contexts of its workflow.

    Returns:
        The reason to print.
    """
    if "strategy" in spec:
        return "uses a matrix"
    if spec.get("needs"):
        return "needs the result of another job"
    if "ubuntu" not in text_of(render(spec.get("runs-on", ""), contexts)):
        return "needs another runner"
    if "write" in (spec.get("permissions") or {}).values():
        return "has a write scope"
    action = _foreign_action(spec.get("steps", []))
    return f"uses {action}" if action else ""


def parse_file(text: str) -> dict[str, str]:
    """Read ``name=value`` and ``name<<END`` entries of GITHUB_OUTPUT and GITHUB_ENV.

    Args:
        text: Content of the file.

    Returns:
        The values by name.
    """
    values: dict[str, str] = {}
    lines = iter(text.splitlines())
    for line in lines:
        name, sign, value = line.partition("=")
        if "<<" in name:
            name, _, end = line.partition("<<")
            values[name] = "\n".join(takewhile(partial(ne, end), lines))
        elif sign:
            values[name] = value
    return values
