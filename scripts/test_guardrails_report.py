"""The step that decides whether common-guardrails-report sends a report (CMN-REPORT-001)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, step

URL = "https://forseti.example"


def decide(tmp_path: Path, status: int = 0, code: str = "401", **env: str) -> tuple[int, str, str]:
    """Run the step with a curl stub.

    Args:
        tmp_path: Work directory.
        status: Exit status of curl.
        code: HTTP status that curl prints.
        env: Overrides of the step environment.

    Returns:
        The exit status, the step outputs and the log.
    """
    stub = tmp_path / "curl"
    stub.write_text(f'#!/bin/sh\ncat > "{tmp_path}/headers"\nprintf %s "{code}"\nexit {status}\n')
    stub.chmod(0o755)
    output = tmp_path / "output"
    output.write_text("")
    base = {"URL": URL, "REF_TYPE": "tag", "CF_ACCESS_CLIENT_ID": "", "CF_ACCESS_CLIENT_SECRET": ""}
    done = subprocess.run(
        ["bash", "-e", "-c", step("common-guardrails-report.yml", "report", "Decide")],
        env={**base, **env, "GITHUB_OUTPUT": str(output), "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, output.read_text(), done.stdout


def test_server_that_answers_gets_the_report(tmp_path: Path) -> None:
    """Any answer counts, also a refusal, so the action then fails the job."""
    status, outputs, _ = decide(tmp_path)
    assert (status, outputs) == (0, "send=true\n")


@pytest.mark.parametrize(("exit_status", "code"), [(6, "000"), (28, "000"), (0, "502"), (0, "530")])
def test_address_that_does_not_answer_warns(tmp_path: Path, exit_status: int, code: str) -> None:
    """No connection, or a gateway without its server, warns and passes."""
    status, outputs, log = decide(tmp_path, exit_status, code)
    assert (status, outputs) == (0, "")
    assert "::warning::" in log


@pytest.mark.parametrize("env", [{"URL": ""}, {"REF_TYPE": "branch"}])
def test_nothing_is_sent_without_an_address_or_a_tag(tmp_path: Path, env: dict[str, str]) -> None:
    """A branch push and an unset variable send nothing."""
    status, outputs, log = decide(tmp_path, **env)
    assert (status, outputs) == (0, "")
    assert "::notice::" in log


def test_address_without_tls_fails(tmp_path: Path) -> None:
    """The action would send a token, so only https passes."""
    status, outputs, _ = decide(tmp_path, URL="http://forseti.example")
    assert (status, outputs) == (1, "")


def test_access_headers_reach_curl_on_standard_input(tmp_path: Path) -> None:
    """The Access gateway answers for its server only with the service token."""
    decide(tmp_path, CF_ACCESS_CLIENT_ID="id", CF_ACCESS_CLIENT_SECRET="hidden")
    assert (tmp_path / "headers").read_text() == "CF-Access-Client-Id: id\nCF-Access-Client-Secret: hidden\n"


def test_a_refused_report_fails_the_job() -> None:
    """The action warns by default; this workflow turns that off."""
    parsed = yaml.safe_load((WORKFLOWS / "common-guardrails-report.yml").read_text())
    action = parsed["jobs"]["report"]["steps"][-1]
    assert action["with"]["fail-on-error"] == "true"
    assert action["if"] == "steps.server.outputs.send == 'true'"
