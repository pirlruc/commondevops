"""Decide when a call that needs other jobs can start on this machine.

A call starts when each job that it needs ran here in full, or is off on GitHub
too. Its condition and inputs then read the results of those jobs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from actions_render import condition
from ops_local_job import Result

_OUTPUT = re.compile(r"\bneeds\.([\w-]+)\.outputs\.([\w-]+)")
# A condition with one of these runs after a failed or skipped need too.
_ANYWAY = re.compile(r"\b(?:always|cancelled)\(\)")


@dataclass
class Waiting:
    """A call that needs other jobs of its workflow."""

    label: str
    prefix: str
    spec: dict[str, Any]
    base: Path
    contexts: dict[str, Any]

    def needs(self) -> dict[str, str]:
        """Return the label of each needed job by its id."""
        needs = self.spec["needs"]
        return {name: f"{self.prefix}{name}" for name in ([needs] if isinstance(needs, str) else needs)}


def _part_of(label: str, names: Iterable[str]) -> bool:
    """Return whether one of the names is the job with the label, or one that it calls."""
    return any(name == label or name.startswith(f"{label} / ") for name in names)


def _unknown_output(item: Waiting, results: list[Result]) -> str:
    """Return the first output that the call reads and no result has, or an empty string."""
    known = {result.name: result.outputs for result in results}
    for name, output in _OUTPUT.findall(str(item.spec)):
        if output not in known.get(f"{item.prefix}{name}", {}):
            return f"reads the output {output} of {name}, which is not known here"
    return ""


def blocked(item: Waiting, results: list[Result], gaps: list[str], off: list[str]) -> str:
    """Return why the needs of a call are not complete, or an empty string.

    Args:
        item: The call.
        results: Results so far.
        gaps: Names of the jobs that did not run here.
        off: Names of the jobs whose condition is false.
    """
    ran = [result.name for result in results]
    for name, label in item.needs().items():
        if _part_of(label, gaps) or not (_part_of(label, ran) or label in off):
            return f"needs {name}, which did not run here in full"
    return _unknown_output(item, results)


def _need(label: str, results: list[Result]) -> dict[str, Any]:
    """Return the ``needs`` entry of one job, as GitHub fills it."""
    own = [result for result in results if _part_of(label, [result.name])]
    if not own:
        return {"result": "skipped", "outputs": {}}
    state = "failure" if any(result.failed for result in own) else "success"
    return {"result": state, "outputs": own[0].outputs if own[0].name == label else {}}


def starts(item: Waiting, results: list[Result]) -> dict[str, Any] | None:
    """Return the contexts of a call that starts, or None when GitHub skips it.

    Args:
        item: A call that is not blocked.
        results: Results so far.

    Raises:
        ExpressionError: The condition cannot be read here.
    """
    needs = {name: _need(label, results) for name, label in item.needs().items()}
    gate = item.spec.get("if")
    if not _ANYWAY.search(str(gate)) and any(need["result"] != "success" for need in needs.values()):
        return None
    contexts = {**item.contexts, "needs": needs}
    return contexts if condition(gate, contexts) else None
