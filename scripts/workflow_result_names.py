"""Find result names that two parallel calls of a reusable workflow share (CI-058).

A workflow with a ``concurrency_suffix`` input can run twice in one run. A fixed
artifact name fails the second upload, and a fixed SARIF category closes the
alerts of the first.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

# Action prefix, the input that names the result, and what the result is.
_NAMED = (
    ("actions/upload-artifact@", "name", "artifact name"),
    ("github/codeql-action/upload-sarif@", "category", "SARIF category"),
    ("github/codeql-action/analyze@", "category", "SARIF category"),
)


def _step_errors(step: dict[str, Any]) -> Iterator[str]:
    """Yield the fixed result name of one step.

    Args:
        step: One parsed step.

    Yields:
        One line when the name has no ``inputs`` or ``matrix`` expression.
    """
    for prefix, key, label in _NAMED:
        if not str(step.get("uses", "")).startswith(prefix):
            continue
        value = str((step.get("with") or {}).get(key, ""))
        if "inputs." not in value and "matrix." not in value:
            yield f"{label} '{value or 'default'}' does not carry concurrency_suffix (CI-058)"


def result_name_errors(workflow: dict[Any, Any]) -> list[str]:
    """Return the fixed result names of one parsed workflow.

    Args:
        workflow: One parsed workflow file. YAML 1.1 reads the key ``on`` as True.

    Returns:
        One line per name, starting with the job. Empty without the input.
    """
    triggers = workflow.get("on", workflow.get(True))
    call = (triggers.get("workflow_call") if isinstance(triggers, dict) else None) or {}
    if "concurrency_suffix" not in (call.get("inputs") or {}):
        return []
    return [
        f"{name}: {error}"
        for name, job in (workflow.get("jobs") or {}).items()
        for step in job.get("steps") or []
        for error in _step_errors(step)
    ]
