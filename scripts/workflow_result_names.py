"""Find result names that two parallel calls of a reusable workflow share (CI-058).

A workflow with a ``concurrency_suffix`` input can run twice in one run. A fixed
artifact name fails the second upload, and a fixed SARIF category closes the
alerts of the first. The suffix can be a path, and an artifact name cannot hold a
slash, so a step has to clean it first.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

_STEP = re.compile(r"\bsteps\.([\w-]+)\.outputs\b")

# Action prefix, the input that names the result, and what the result is.
_NAMED = (
    ("actions/upload-artifact@", "name", "artifact name"),
    ("github/codeql-action/upload-sarif@", "category", "SARIF category"),
    ("github/codeql-action/analyze@", "category", "SARIF category"),
)


def _varies(value: str, steps: dict[str, dict[str, Any]]) -> bool:
    """Return whether a name depends on an input, a matrix value, or a step that reads one."""
    if "inputs." in value or "matrix." in value:
        return True
    return any(_varies(str(steps.get(name, {}).get("env")), {}) for name in _STEP.findall(value))


def _step_errors(step: dict[str, Any], steps: dict[str, dict[str, Any]]) -> Iterator[str]:
    """Yield the wrong result name of one step.

    Args:
        step: One parsed step.
        steps: Steps of the job by id.

    Yields:
        One line when the name is fixed, or when an artifact has the raw suffix.
    """
    for prefix, key, label in _NAMED:
        if not str(step.get("uses", "")).startswith(prefix):
            continue
        value = str((step.get("with") or {}).get(key, ""))
        if key == "name" and "inputs.concurrency_suffix" in value:
            yield f"{label} '{value}' has the raw concurrency_suffix, and a path is not a valid name (CI-058)"
        elif not _varies(value, steps):
            yield f"{label} '{value or 'default'}' does not carry concurrency_suffix (CI-058)"


def _accepts_suffix(workflow: dict[Any, Any]) -> bool:
    """Return whether ``workflow_call`` has the input. YAML 1.1 reads the key ``on`` as True."""
    triggers = workflow.get("on", workflow.get(True))
    call = triggers.get("workflow_call") if isinstance(triggers, dict) else None
    return "concurrency_suffix" in ((call or {}).get("inputs") or {})


def result_name_errors(workflow: dict[Any, Any]) -> list[str]:
    """Return the fixed result names of one parsed workflow.

    Args:
        workflow: One parsed workflow file.

    Returns:
        One line per name, starting with the job. Empty without the input.
    """
    if not _accepts_suffix(workflow):
        return []
    return [
        f"{name}: {error}"
        for name, job in workflow["jobs"].items()
        for step in job.get("steps") or []
        for error in _step_errors(step, {item.get("id", ""): item for item in job["steps"]})
    ]
