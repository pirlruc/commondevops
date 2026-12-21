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
from actions_render import condition, render
from actions_tokens import ExpressionError

CHECKOUT = "actions/checkout@"
# Actions of this repository. A local run reads them from the tool checkout.
OWN_ACTIONS = "pirlruc/commondevops/"
# Actions with no effect on the result of a check, or with a local equivalent.
IGNORED = ("actions/setup-python@", "actions/setup-node@", "actions/upload-artifact@")


def _is_off(step: Mapping[str, Any], contexts: Mapping[str, Any]) -> bool:
    """Return whether the inputs alone turn a step off.

    A condition that reads an earlier step has no answer yet, so the step counts.
    """
    known = {key: value for key, value in contexts.items() if key in ("github", "inputs")}
    try:
        return not condition(step.get("if"), known)
    except ExpressionError:
        return False


def _foreign_action(steps: list[dict[str, Any]], contexts: Mapping[str, Any]) -> str:
    """Return the first action that would run and has no local equivalent."""
    actions = (str(step["uses"]) for step in steps if "uses" in step and not _is_off(step, contexts))
    return next((name.split("@")[0] for name in actions if not name.startswith((CHECKOUT, OWN_ACTIONS, "./", *IGNORED))), "")


def _foreign_image(container: Any, contexts: Mapping[str, Any]) -> str:
    """Return the job image unless it is one of our CI images.

    Those only hold the pinned tools, which the local run installs itself.
    """
    image = container.get("image", "") if isinstance(container, dict) else container or ""
    name = text_of(render(image, contexts))
    return "" if name.startswith("ghcr.io/pirlruc/ci-") else name.split("@")[0]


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
    if part := _foreign_action(spec.get("steps", []), contexts) or _foreign_image(spec.get("container"), contexts):
        return f"uses {part}"
    return ""


def check_upload(step: Mapping[str, Any], contexts: Mapping[str, Any]) -> None:
    """Reject an artifact name that GitHub rejects. The upload itself does not run.

    Args:
        step: A step with an ignored action.
        contexts: Expression contexts of the job.

    Raises:
        ValueError: The name has a character that an artifact cannot have.
    """
    if str(step["uses"]).startswith("actions/upload-artifact@"):
        name = text_of(render((step.get("with") or {}).get("name", "artifact"), contexts))
        if not name or set(name) & set('":<>|*?\r\n\\/'):
            raise ValueError(f"the artifact name is not valid: {name!r}")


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
