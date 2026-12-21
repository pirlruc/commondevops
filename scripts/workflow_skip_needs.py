"""CI-071: a job that needs a skippable job uses a status function.

Vendored from github-scaffold 1.23.0 scripts/caller_lint/needs.py. The only change is
the parentheses around one message (ruff ISC004).

A job whose own ``if:`` can skip it is skippable, and any job that needs a
skippable job without an unconditional ``always()`` is transitively skippable.
A job that ``needs`` a skippable job runs under an implicit ``success()``, so
it is skipped too and a required check reports skipped instead of failing.
The dependent job's ``if:`` must call ``always()``, ``!cancelled()``, or
``failure()``, and name the accepted ``needs.<job>.result`` values. An
aggregate job that passes ``toJSON(needs)`` to its callee names them there.
"""

from __future__ import annotations

import re
from typing import Any

STATUS_RE = re.compile(r"\b(always|failure)\(\)|!\s*cancelled\(\)")
UNCONDITIONAL_ALWAYS_RE = re.compile(r"^(?:\$\{\{\s*)?always\(\)(?:\s*\}\})?$")


def _needs(job: dict[str, Any]) -> list[str]:
    """Job names in ``needs``, as a list."""
    raw = job.get("needs") or []
    if isinstance(raw, str):
        return [raw]
    return [str(item) for item in raw] if isinstance(raw, list) else []


def _if_text(job: dict[str, Any]) -> str:
    """The job condition as text, or an empty string."""
    cond = job.get("if")
    return "" if cond is None else str(cond).strip()


def _passes_all_results(job: dict[str, Any]) -> bool:
    """True when the job hands every needs result to its callee."""
    with_block = job.get("with") or {}
    if not isinstance(with_block, dict):
        return False
    return any("toJSON(needs)" in str(value) for value in with_block.values())


def _unnamed_results(job: dict[str, Any], optional: list[str]) -> list[str]:
    """Skippable needs whose result the condition does not name."""
    if _passes_all_results(job):
        return []
    cond = _if_text(job)
    return [need for need in optional if f"needs.{need}.result" not in cond]


def _is_directly_skippable(job: object) -> bool:
    """True when a job has a conditional ``if:`` that is not unconditional ``always()``."""
    if not isinstance(job, dict):
        return False
    cond = _if_text(job)
    return bool(cond) and UNCONDITIONAL_ALWAYS_RE.match(cond) is None


def _can_propagate_skip(job: object, skippable: set[str]) -> bool:
    """True when a job inherits skippability through one of its ``needs``."""
    if not isinstance(job, dict):
        return False
    if UNCONDITIONAL_ALWAYS_RE.match(_if_text(job)):
        return False
    return any(need in skippable for need in _needs(job))


def _compute_skippable(jobs: dict[str, Any]) -> set[str]:
    """Return every directly or transitively skippable job name."""
    skippable = {str(name) for name, job in jobs.items() if _is_directly_skippable(job)}
    while True:
        added = {
            str(name)
            for name, job in jobs.items()
            if str(name) not in skippable and _can_propagate_skip(job, skippable)
        }
        if not added:
            return skippable
        skippable.update(added)


def _job_errors(name: str, job: dict[str, Any], skippable: set[str]) -> list[str]:
    """CI-071 failures for one dependent job."""
    optional = [need for need in _needs(job) if need in skippable]
    if not optional:
        return []
    if not STATUS_RE.search(_if_text(job)):
        return [
            (
                f"{name}: needs skippable job(s) {', '.join(optional)} but its if: has no "
                "status function (always(), !cancelled(), failure()) (CI-071)"
            )
        ]
    return [
        f"{name}: if: does not name needs.{need}.result (CI-071)"
        for need in _unnamed_results(job, optional)
    ]


def skip_needs_errors(jobs: dict[str, Any]) -> list[str]:
    """CI-071 failures for every job in one workflow."""
    skippable = _compute_skippable(jobs)
    errors: list[str] = []
    for name, job in jobs.items():
        if isinstance(job, dict):
            errors.extend(_job_errors(str(name), job, skippable))
    return errors
