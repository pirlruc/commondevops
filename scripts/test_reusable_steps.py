"""Run steps of the reusable workflows with stub tools and a real git."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step

SCRIPTS = Path(__file__).resolve().parent


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A git repository with a proto folder and stub docker and curl."""
    (tmp_path / "bin").mkdir()
    for tool, extra in (("docker", ""), ("curl", 'cat >> "$LOG.stdin"\n')):
        stub = tmp_path / "bin" / tool
        stub.write_text(f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n{extra}')
        stub.chmod(0o755)
    (tmp_path / "api" / "proto").mkdir(parents=True)
    (tmp_path / "api" / "proto" / "m.proto").write_text('syntax = "proto3";\n')
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


@pytest.mark.parametrize(
    ("workdir", "lint", "against"),
    [
        (".", "lint .", "breaking . --against .git#branch=origin/main"),
        ("api/proto", "lint api/proto", "breaking api/proto --against .git#branch=origin/main,subdir=api/proto"),
        ("./api/", "lint api", "breaking api --against .git#branch=origin/main,subdir=api"),
    ],
)
def test_buf_reads_git_from_the_root(work: Path, workdir: str, lint: str, against: str) -> None:
    """A subdirectory has no .git, so buf runs at the root and gets the directory."""
    script = step("common-buf.yml", "buf", "buf lint and breaking")
    env = {"WORKDIR": workdir, "BASE_REF": "main", "BEFORE_SHA": "", "BUF_IMAGE": "buf"}
    code, log = run(work, script, **env)
    assert code == 0
    calls = [line.split(" buf ", 1)[1] for line in log.splitlines()]
    assert calls == [lint, against]
    assert log.count(f"-v {work}:/workspace") == 2


@pytest.mark.parametrize(("results", "code"), [('{"a": {"result": "success"}}', 0), ("{}", 1), ('{"a": {"result": "cancelled"}}', 1)])
def test_aggregate_needs_results(work: Path, results: str, code: int) -> None:
    """No job result at all is not a pass (CI-035)."""
    script = step("common-security-aggregate.yml", "aggregate", "Fail when")
    assert run(work, script, RESULTS=results, ADVISORY_JOBS="[]", SCRIPTS_REF="")[0] == code


@pytest.mark.parametrize(
    ("path", "code"),
    [("", 0), ("scripts/check-ansible-guardrails.py", 0), ("scripts/typo.py", 1)],
)
def test_ansible_rejects_a_named_script_that_is_missing(work: Path, path: str, code: int) -> None:
    """Only the default path and an empty value are optional."""
    script = step("common-ansible-verify.yml", "verify", "Caller guardrail script")
    assert run(work, script, CHECK_SCRIPT=path)[0] == code


def test_token_audit_keeps_the_token_out_of_the_arguments(work: Path) -> None:
    """Every local process can read an argument."""
    token = "not-a-real-token"
    code, log = run(work, f"sh {SCRIPTS}/check-token-expiry.sh", CHECKOUT_TOKEN=token)
    assert code == 1  # The stub returns no expiry header.
    assert token not in log
    assert (work / "log.stdin").read_text() == f"Authorization: Bearer {token}\n"


def test_orchestrator_audits_every_token_it_accepts() -> None:
    """A PAT that the caller passes has its expiry checked (CI-038)."""
    text = (WORKFLOWS / "devops-security-orchestrator.yml").read_text()
    parsed = yaml.safe_load(text)
    accepted = set(parsed[True]["workflow_call"]["secrets"])
    audited = "".join(parsed["jobs"]["token-audit"]["secrets"].values())
    assert {name for name in accepted if f"secrets.{name} " not in audited} == set()
