"""The local runner executes steps with the rules of Actions.

Covered here: values that one step hands to the next, the difference between a
collected failure and one that stops the job, the choice of shell and folder,
and the refusal to run a step that would change the host system.
Checkouts are covered in ``test_ops_local_checkout.py``.
"""

from __future__ import annotations

from pathlib import Path

from local_repos import execute


def test_outputs_environment_and_path_reach_the_next_step(tmp_path: Path) -> None:
    """GITHUB_OUTPUT, GITHUB_ENV, and GITHUB_PATH work, with multi-line values."""
    writes = (
        'echo "one=1" >> "$GITHUB_OUTPUT"; printf "two<<END\\na\\nb\\nEND\\n" >> "$GITHUB_OUTPUT"\n'
        'echo "SET=yes" >> "$GITHUB_ENV"; echo "/extra" >> "$GITHUB_PATH"'
    )
    reads = 'echo "$ONE|$TWO|$SET|$SHARED|${PATH%%:*}|${{ env.SET }}"'
    env = {"ONE": "${{ steps.w.outputs.one }}", "TWO": "${{ steps.w.outputs.two }}"}
    result = execute(tmp_path, {"id": "w", "run": writes}, {"run": reads, "env": env})
    assert "1|a\nb|yes|hi|/extra|yes" in result.log


def test_a_collected_failure_does_not_stop_the_job(tmp_path: Path) -> None:
    """continue-on-error keeps the outcome, and a later gate reads it."""
    result = execute(
        tmp_path,
        {"id": "lint", "run": "exit 3", "continue-on-error": True},
        {"run": 'echo "saw ${{ steps.lint.outcome }}"'},
    )
    assert not result.failed
    assert "saw failure" in result.log


def test_a_failure_stops_the_job_except_for_always(tmp_path: Path) -> None:
    """The rest is skipped."""
    result = execute(
        tmp_path,
        {"run": "false"},
        {"run": "echo never"},
        {"id": "off", "if": "false", "run": "echo never"},
        {"if": "always()", "run": 'echo "last ${{ steps.off.outcome }}"'},
    )
    assert result.failed
    assert "never" not in result.log
    assert "last skipped" in result.log


def test_a_step_that_changes_the_system_never_runs(tmp_path: Path) -> None:
    """It is named instead."""
    result = execute(tmp_path, {"name": "Install", "run": "sudo touch /x"}, {"uses": "actions/setup-python@v7"})
    assert result.skipped == ["Install (changes the system)"]
    assert result.log == ""


def test_shell_and_folder_follow_the_job(tmp_path: Path) -> None:
    """A container job runs sh. The defaults of the job come first."""
    show = {"run": 'echo "bash:${BASH_VERSION:+yes}"; basename "$PWD"'}
    defaults = {"run": {"working-directory": "sub", "shell": "bash"}}
    log = execute(tmp_path, {"run": "mkdir sub", "working-directory": "."}, show, defaults=defaults, container={"image": "x"}).log
    assert "bash:yes\nsub" in log


def test_an_artifact_name_that_github_rejects_fails(tmp_path: Path) -> None:
    """The upload does not run here, so only the name shows the fault."""
    upload = {"uses": "actions/upload-artifact@v7", "with": {"name": "results-${{ inputs.word }}"}}
    assert not execute(tmp_path / "a", upload).failed
    upload["with"] = {"name": "results-docker/Dockerfile"}
    result = execute(tmp_path / "b", upload)
    assert result.failed
    assert "the artifact name is not valid" in result.log
