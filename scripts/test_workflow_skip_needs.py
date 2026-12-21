"""CI-071 fixtures. Vendored from github-scaffold 1.23.0 tests/test_caller_needs.py."""

from __future__ import annotations

from typing import Any

import yaml
from workflow_skip_needs import skip_needs_errors


def jobs(text: str) -> dict[str, Any]:
    """Parse a jobs mapping."""
    found: dict[str, Any] = yaml.safe_load(text)["jobs"]
    return found


SKIPPABLE = """
jobs:
  build:
    if: github.event_name == 'push'
    runs-on: ubuntu-24.04
    steps: [{run: "true"}]
"""


def test_implicit_success_fails() -> None:
    errors = skip_needs_errors(jobs(SKIPPABLE + "  deploy:\n    needs: build\n    runs-on: x\n"))
    assert errors and "status function" in errors[0]


def test_status_function_without_result_fails() -> None:
    text = SKIPPABLE + "  deploy:\n    needs: [build]\n    if: always()\n    runs-on: x\n"
    errors = skip_needs_errors(jobs(text))
    assert errors == ["deploy: if: does not name needs.build.result (CI-071)"]


def test_not_cancelled_with_results_passes() -> None:
    parsed = jobs(SKIPPABLE)
    parsed["deploy"] = {
        "needs": ["build"],
        "if": (
            "${{ !cancelled() && (needs.build.result == 'success'"
            " || needs.build.result == 'skipped') }}"
        ),
        "runs-on": "x",
    }
    assert skip_needs_errors(parsed) == []


def test_aggregate_passing_all_results_passes() -> None:
    text = SKIPPABLE + (
        "  required:\n    needs: [build]\n    if: always()\n"
        "    uses: o/r/.github/workflows/agg.yml@sha\n"
        "    with:\n      results: ${{ toJSON(needs) }}\n"
    )
    assert skip_needs_errors(jobs(text)) == []


def test_needs_of_unconditional_job_is_fine() -> None:
    text = "jobs:\n  a:\n    runs-on: x\n  b:\n    needs: a\n    runs-on: x\n"
    assert skip_needs_errors(jobs(text)) == []


def test_malformed_entries_are_ignored() -> None:
    text = (
        "jobs:\n  a: oops\n  b:\n    needs: {x: 1}\n    runs-on: x\n"
        "  c:\n    if: x\n    needs: [a]\n    with: oops\n"
    )
    assert skip_needs_errors(jobs(text)) == []


def test_bad_with_block_still_needs_results() -> None:
    text = SKIPPABLE + "  agg:\n    needs: build\n    if: always()\n    with: nope\n"
    assert skip_needs_errors(jobs(text)) == ["agg: if: does not name needs.build.result (CI-071)"]


def test_transitive_skip_propagates_to_downstream_jobs() -> None:
    cond = (
        "${{ !cancelled() && (needs.build.result == 'success'"
        " || needs.build.result == 'skipped') }}"
    )
    text = (
        SKIPPABLE
        + "  stage:\n"
        + "    needs: build\n"
        + f"    if: {cond}\n"
        + "    runs-on: x\n"
        + "  publish:\n"
        + "    needs: stage\n"
        + "    runs-on: x\n"
    )
    errors = skip_needs_errors(jobs(text))
    assert errors == [
        (
            "publish: needs skippable job(s) stage but its if: has no "
            "status function (always(), !cancelled(), failure()) (CI-071)"
        )
    ]


def test_unconditional_always_breaks_transitive_skip() -> None:
    text = (
        SKIPPABLE
        + "  required:\n"
        + "    needs: [build]\n"
        + "    if: always()\n"
        + "    uses: o/r/.github/workflows/agg.yml@sha\n"
        + "    with:\n"
        + "      results: ${{ toJSON(needs) }}\n"
        + "  after:\n"
        + "    needs: required\n"
        + "    runs-on: x\n"
    )
    assert skip_needs_errors(jobs(text)) == []
