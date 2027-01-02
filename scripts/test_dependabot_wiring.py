"""The Dependabot check and its token reach the callers (CMN-AUDIT22-001-T13)."""

from __future__ import annotations

from pathlib import Path

import yaml
from release_steps import WORKFLOWS, step
from release_steps import run as tool_run


def workflow(name: str) -> dict:
    """Return one parsed workflow. YAML reads a bare ``on`` key as True."""
    return yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text())


def ops() -> dict:
    """Return the parsed orchestrator."""
    return workflow("ops-repo-ci")


def test_ops_repo_ci_forwards_the_input() -> None:
    """The orchestrator has the input, off by default, and gives it to the doc lint."""
    parsed = ops()
    given = parsed[True]["workflow_call"]["inputs"]["run_dependabot_policy"]
    assert (given["type"], given["default"]) == ("boolean", False)
    assert given["description"] == workflow("common-doc-verify")[True]["workflow_call"]["inputs"]["run_dependabot_policy"]["description"]
    assert parsed["jobs"]["docs"]["with"]["run_dependabot_policy"] == "${{ inputs.run_dependabot_policy }}"


def test_the_self_ci_turns_it_on() -> None:
    """commondevops checks its own Dependabot file."""
    parsed = workflow("devops-ci")
    assert parsed["jobs"]["ops-ci"]["with"]["run_dependabot_policy"] is True


def test_ops_repo_ci_passes_the_scaffold_token() -> None:
    """The doc lint checks the scaffold out with the optional secret."""
    parsed = ops()
    assert parsed[True]["workflow_call"]["secrets"]["scaffold_token"]["required"] is False
    assert parsed["jobs"]["docs"]["secrets"] == {"scaffold_token": "${{ secrets.scaffold_token }}"}


def test_the_self_ci_passes_the_scaffold_token() -> None:
    """The guardrails token also has to read github-scaffold."""
    parsed = workflow("devops-ci")
    assert parsed["jobs"]["ops-ci"]["secrets"]["scaffold_token"] == "${{ secrets.GUARDRAILS_READ_TOKEN }}"


def test_the_script_tests_have_the_scaffold() -> None:
    """The tests of the real checker run in CI, and are skipped only without the secret."""
    parsed = workflow("devops-ci")
    found = [
        item
        for item in parsed["jobs"]["script-tests"]["steps"]
        if item.get("with", {}).get("repository") == "pirlruc/github-scaffold"
    ]
    assert [(item["with"]["path"], item["if"]) for item in found] == [
        (".github/scaffold", "github.event.pull_request.user.login != 'dependabot[bot]'")
    ]


VENDORED = "Check workflow policy"


def test_the_vendored_check_takes_the_secret() -> None:
    """The secret reads a private source; without it the job token stays."""
    found = next(item for item in ops()["jobs"]["workflow-policy"]["steps"] if item.get("name", "").startswith(VENDORED))
    assert found["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert found["env"]["VENDORED_TOKEN"] == "${{ secrets.scaffold_token || github.token }}"


def test_only_the_vendored_check_gets_the_secret(tmp_path: Path) -> None:
    """The other checks keep the job token, and a finding still fails the step."""
    python = '#!/bin/sh\necho "$(basename "$1") $GH_TOKEN" >> "$LOG"\ncase "$1" in *vendored*) exit 1 ;; esac\n'
    (tmp_path / "bin").mkdir()
    venv = tmp_path / "bin" / "python3"
    venv.write_text(
        "#!/bin/sh\nmkdir -p .ci-venv/bin\nprintf '#!/bin/sh\\n:\\n' > .ci-venv/bin/pip\n"
        f"cat > .ci-venv/bin/python <<'STUB'\n{python}STUB\nchmod +x .ci-venv/bin/*\n"
    )
    venv.chmod(0o755)
    env = {"GH_TOKEN": "job", "VENDORED_TOKEN": "secret", "POLICY": "false", "JOBS": "true", "PARITY": "false", "VENDORED": "true"}
    code, log = tool_run(tmp_path, step("ops-repo-ci.yml", "workflow-policy", VENDORED), **env)
    assert code == 1
    assert log.splitlines() == ["check_workflow_jobs.py job", "check_vendored_copies.py secret"]
