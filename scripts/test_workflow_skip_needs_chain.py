"""CI-071 fixtures for a skip that travels through several jobs."""

from __future__ import annotations

from test_workflow_skip_needs import SKIPPABLE, jobs
from workflow_skip_needs import skip_needs_errors


def test_transitive_skip_propagates_to_downstream_jobs() -> None:
    """A skip travels through a job in between."""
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
    """A job with a plain always() stops the skip."""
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
