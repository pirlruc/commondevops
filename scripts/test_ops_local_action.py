"""The local runner executes a composite action from the workspace.

Reusable workflows check out this repository and then call its actions by path.
The local result has to show the same failure as the job on GitHub.
"""

from __future__ import annotations

from base64 import b64encode
from pathlib import Path
from typing import Any

import pytest
from local_repos import execute, github
from ops_local_action import NO_TOKEN
from ops_local_rules import unsupported

ACTION = """
inputs:
  word: {default: none}
  token: {required: true}
outputs:
  said: {value: "${{ steps.say.outputs.said }}"}
runs:
  using: composite
  steps:
    - {id: say, shell: bash, run: 'echo "said=${{ inputs.word }}-${{ inputs.token }}" >> "$GITHUB_OUTPUT"; basename "$GITHUB_ACTION_PATH"; echo KEPT=1 >> "$GITHUB_ENV"'}
    - {if: inputs.word == 'bad', shell: bash, run: exit 4}
"""


def action(text: str = ACTION) -> dict[str, Any]:
    """Return the step that writes the action. Encoded, so its expressions stay."""
    return {"run": f"mkdir tool; echo {b64encode(text.encode()).decode()} | base64 -d > tool/action.yml"}


def test_inputs_and_outputs_cross_the_border(tmp_path: Path) -> None:
    """The action sees its inputs only, and the job sees the outputs only."""
    reads = {"run": 'echo "[${{ steps.a.outputs.said }}|${{ steps.say.outputs.said }}|${{ inputs.word }}]$KEPT$GITHUB_ACTION_PATH"'}
    result = execute(tmp_path, action(), {"id": "a", "uses": "./tool", "with": {"word": "yes"}}, reads)
    assert not result.failed
    assert f"[yes-{NO_TOKEN}||hi]1\n" in result.log
    assert "\ntool\n" in result.log


def test_a_failed_action_fails_the_job(tmp_path: Path) -> None:
    """The steps after it do not run."""
    result = execute(tmp_path, action(), {"uses": "./tool", "with": {"word": "bad"}}, {"run": "echo never"})
    assert result.failed
    assert "never" not in result.log


@pytest.mark.parametrize(
    ("text", "values", "message"),
    [("runs: {using: node24}", {}, "not a composite action"), (ACTION, {"typo": "1"}, "unknown inputs: typo")],
)
def test_an_action_that_cannot_run_is_an_error(
    tmp_path: Path, text: str, values: dict[str, str], message: str
) -> None:
    """A wrong call is not skipped."""
    result = execute(tmp_path, action(text), {"uses": "./tool", "with": values})
    assert result.failed
    assert message in result.log


def test_only_a_foreign_action_that_would_run_excludes_the_job(tmp_path: Path) -> None:
    """A condition on the inputs decides before the run. One on a step cannot."""
    contexts = {"github": github("a"), "inputs": {"on": False}, "secrets": {}}
    off = {"uses": "org/x@v1", "if": "inputs.on"}
    late = {"uses": "org/x@v1", "if": "steps.a.outputs.b"}
    spec = {"runs-on": "ubuntu-24.04"}
    assert unsupported({**spec, "steps": [off]}, contexts) == ""
    assert unsupported({**spec, "steps": [late]}, contexts) == "uses org/x"
    result = execute(tmp_path, {"name": "Foreign", "uses": "org/x@v1"})
    assert "Foreign has no local equivalent" in result.log


def test_an_action_of_this_repository_comes_from_the_tool_checkout(tmp_path: Path) -> None:
    """The job has no copy of it in the workspace."""
    folder = tmp_path / "tools" / ".github/actions/x"
    folder.mkdir(parents=True)
    (folder / "action.yml").write_text(ACTION)
    result = execute(tmp_path, {"uses": f"pirlruc/commondevops/.github/actions/x@{'a' * 40}", "with": {"word": "yes"}})
    assert not result.failed
    assert "\nx\n" in result.log
