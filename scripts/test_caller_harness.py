"""Tests for the caller harness (CI-034, CI-035).

The harness proves that a reusable workflow works without the scripts of this
repository. These tests prove that the harness itself covers every workflow and
that a call with the wrong result cannot pass.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import caller_harness as ch
import check_concurrency_groups
import check_workflow_jobs
import pytest

SHA = "a" * 40
SOURCE = ch.Source()
DATA = SOURCE.data()


def test_every_reusable_has_both_inputs_or_a_reason() -> None:
    """A new workflow cannot be forgotten."""
    assert SOURCE.gaps() == []


def test_the_caller_has_no_scripts_folder() -> None:
    """A step that needs a helper of this repository must fail there."""
    assert [name for name in {**DATA["files"], **DATA["changes"]} if name.startswith("scripts/")] == []


CALLS = {name: job for name, job in ch.caller_workflow(SOURCE, SHA)["jobs"].items() if name != "verdict"}


@pytest.mark.parametrize("name", CALLS)
def test_every_call_is_pinned_and_known(name: str) -> None:
    """The commit under test is in uses and in scripts_ref, and no input is made up."""
    job = CALLS[name]
    assert job["uses"].endswith(f"@{SHA}")
    inputs, _ = SOURCE.interface(job["uses"].split("/")[-1].split(".")[0])
    assert set(job.get("with", {})) <= inputs
    assert job.get("with", {}).get("scripts_ref", SHA) == SHA


def test_the_verdict_waits_for_every_call() -> None:
    """The image name in the fixture is replaced by the pin."""
    assert ch.caller_workflow(SOURCE, SHA)["jobs"]["verdict"]["needs"] == list(CALLS)
    image = CALLS["tofu-verify-pass"]["with"]["image"]
    assert image.startswith("docker.io/") and "@sha256:" in image, "the GHCR package is private"


@pytest.mark.parametrize(
    ("results", "code"),
    [
        ({"a-pass": "success", "a-fail": "failure"}, 0),
        ({"a-pass": "failure", "a-fail": "failure"}, 1),
        ({"a-pass": "success", "a-fail": "success"}, 1),
        ({"a-pass": "skipped"}, 1),
        ({"a-fail": "cancelled"}, 1),
    ],
)
def test_the_verdict_needs_the_expected_result(results: dict[str, str], code: int) -> None:
    """A gate that lets its broken input pass turns the verdict red."""
    needs = json.dumps({name: {"result": result} for name, result in results.items()})
    done = subprocess.run(["bash", "-e", "-c", ch.VERDICT], env={"NEEDS": needs, "PATH": "/usr/bin:/bin"}, check=False)
    assert done.returncode == code


def test_the_rendered_repository_has_two_commits(tmp_path: Path) -> None:
    """The comparison gates need an earlier version."""
    ch.render(SOURCE, tmp_path, SHA, "o/second")
    assert ch.git(tmp_path, "rev-list", "--count", "HEAD") == "2"
    assert ch.git(tmp_path, "branch", "--show-current") == f"feature-harness-{SHA[:12]}"
    assert "paths: {}" not in ch.git(tmp_path, "show", "HEAD~1:api/bad.yaml")
    # The local runner compares with this base, so it has to stay before the changes.
    assert ch.git(tmp_path, "rev-parse", "origin/main") == ch.git(tmp_path, "rev-parse", "HEAD~1")


def test_a_quoted_on_key_is_read(tmp_path: Path) -> None:
    """YAML reads a bare ``on`` as True and a quoted one as a string."""
    folder = tmp_path / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "w.yml").write_text('"on":\n  workflow_call:\n    inputs:\n      a: {type: string}\njobs: {}\n')
    source = ch.Source(root=tmp_path)
    assert source.reusable() == {"w"}
    assert source.interface("w") == ({"a"}, {})


def finished(stdout: str) -> Any:
    """Return a stand-in for subprocess.run."""
    return lambda command, **_: subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")


@pytest.mark.parametrize(
    ("out", "code"),
    [
        ("ok: a-pass / x (1 s)\nFAILED: a-fail / x (1 s)\n", 0),
        ("ok: a-pass / x (1 s)\nok: a-fail / x (1 s)\n", 1),
        ("0 jobs ran\n", 1),
        # A call has one line per job. It failed when any of them did.
        ("ok: a-fail / probe (1 s)\nFAILED: a-fail / scan / image (1 s)\n", 0),
        ("FAILED: a-fail / scan (1 s)\nok: a-fail / upload (1 s)\n", 0),
        ("ok: a-pass / probe (1 s)\nFAILED: a-pass / scan (1 s)\n", 1),
    ],
)
def test_a_local_run_compares_each_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, out: str, code: int) -> None:
    """The exit code of the runner is not enough, because some calls must fail."""
    monkeypatch.setattr(ch.subprocess, "run", finished(out))
    assert ch.run_local(SOURCE, tmp_path) == code


@pytest.mark.parametrize(("conclusion", "code"), [("success", 0), ("failure", 1), (None, 1)])
def test_a_pushed_branch_is_always_deleted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, conclusion: str | None, code: int
) -> None:
    """Also when the verdict never arrives."""
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(ch, "git", lambda _, *args: calls.append(args) or "feature-harness-x")
    runs = [{"status": "completed", "conclusion": conclusion, "html_url": "u"}] if conclusion else []
    monkeypatch.setattr(ch.subprocess, "run", finished(json.dumps({"check_runs": runs})))
    monkeypatch.setattr(ch, "pause", lambda _: None)
    assert ch.run_remote(tmp_path, "o/second", 1) == code
    assert calls[-1] == ("push", "-q", "origin", "--delete", "feature-harness-x")


@pytest.mark.parametrize("mode", ["local", "push"])
def test_the_mode_selects_the_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str) -> None:
    """The rendered folder is temporary."""
    monkeypatch.setattr(ch.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(ch, "run_local", lambda _, folder: 10 + (folder / "README.md").is_file())
    monkeypatch.setattr(ch, "run_remote", lambda *_: 20)
    assert ch.main([mode]) == {"local": 11, "push": 20}[mode]
    assert list((tmp_path / ".cache" / "commondevops-local").iterdir()) == []


def test_a_missing_image_pin_is_an_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The OpenTofu case needs the image that this repository publishes."""
    page = tmp_path / "page.md"
    page.write_text("docker pull pirlruc/ci-iac:latest\n")
    monkeypatch.setattr(ch, "IAC_PAGE", page)
    with pytest.raises(ValueError, match="no ci-iac digest"):
        ch.iac_image()


def test_the_rendered_caller_passes_the_concurrency_check(tmp_path: Path) -> None:
    """The passing call of common-policy checks the caller-harness workflow itself (CI-002)."""
    ch.render(SOURCE, tmp_path, SHA, "o/second")
    assert check_concurrency_groups.main(["check", str(tmp_path / ".github" / "workflows")]) == 0


def test_the_rendered_caller_passes_the_job_check(tmp_path: Path) -> None:
    """The passing call of common-policy checks the jobs of the caller-harness workflow."""
    ch.render(SOURCE, tmp_path, SHA, "o/second")
    assert check_workflow_jobs.main(["check", str(tmp_path / ".github" / "workflows")]) == 0
