"""A harness call can run as another actor, and against its own open issues.

A Dependabot pull request has no Actions secrets (CMN-BOTCHECKS-001), and an
orphan needs an open issue that the manifest lacks (CMN-ORPHAN-001). Both exist
only in a local run.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import caller_harness as ch
import pytest
import run_ops_local

SHA = "c" * 40
SOURCE = ch.Source()
BOT = "dependabot[bot]"
OWNED = "Epic: [HARNESS-001] The deviation of the harness"
ORPHAN = "Epic: [HARNESS-404] Filed past the manifest"


def jobs(group: ch.Group) -> dict[str, Any]:
    """Return the calls of one group."""
    found = ch.caller_workflow(SOURCE, SHA, group)["jobs"]
    return {name: job for name, job in found.items() if name != "verdict"}


# Every call of every group by job name, so a test can ask which runner a call gets.
ALL = {name: (group, job) for group in ch.groups(SOURCE) for name, job in jobs(group).items()}


def test_the_local_runner_takes_another_actor(monkeypatch: pytest.MonkeyPatch) -> None:
    """The actor is also the author of the pull request."""
    monkeypatch.setattr(run_ops_local, "git", lambda _, *args: "https://github.com/o/r.git")
    github = run_ops_local.github_context(Path(), BOT)
    assert github["actor"] == BOT
    assert github["event"]["pull_request"]["user"]["login"] == BOT
    assert run_ops_local.github_context(Path())["actor"] == "local"
    assert run_ops_local._arguments(["w.yml", "--actor", BOT]).actor == BOT


def test_the_pushed_caller_has_only_calls_of_the_pusher() -> None:
    """GitHub cannot run one call as another actor."""
    pushed = jobs(ch.HERE)
    assert "policy-author-pass" in pushed
    assert "policy-dependabot-pass" not in pushed
    assert "scaffold-verify-orphans-fail-pass" not in pushed
    assert set(pushed) == {name for name, (group, _) in ALL.items() if group == ch.HERE}


@pytest.mark.parametrize(
    ("name", "actor", "titles"),
    [
        ("policy-dependabot-pass", BOT, None),
        ("doc-verify-dependabot-pass", BOT, None),
        ("doc-verify-dependabot-fail", BOT, None),
        ("scaffold-verify-orphans-fail-pass", BOT, (OWNED,)),
        ("scaffold-verify-orphans-fail-fail", BOT, (ORPHAN,)),
        ("scaffold-verify-orphans-warn-pass", BOT, (ORPHAN,)),
        ("scaffold-verify-orphans-warn-fail", BOT, (ORPHAN,)),
    ],
)
def test_each_new_case_runs_in_its_group(name: str, actor: str, titles: tuple[str, ...] | None) -> None:
    """The cases of CMN-BOTCHECKS-001 and CMN-ORPHAN-001."""
    assert ALL[name][0] == (actor, titles)


def test_the_orphan_calls_differ_only_as_named() -> None:
    """``fail`` fails by its issue list alone, and ``warn`` passes with the same list."""
    inputs = {name: job["with"] for name, (_, job) in ALL.items() if name.startswith("scaffold-verify-orphans")}
    assert inputs["scaffold-verify-orphans-fail-pass"] == inputs["scaffold-verify-orphans-fail-fail"]
    assert inputs["scaffold-verify-orphans-fail-fail"]["orphans"] == "fail"
    assert inputs["scaffold-verify-orphans-warn-pass"]["orphans"] == "warn"


@pytest.mark.parametrize("name", [name for name, (group, _) in ALL.items() if group != ch.HERE])
def test_every_local_call_is_pinned_and_known(name: str) -> None:
    """As for the pushed calls."""
    job = ALL[name][1]
    assert job["uses"].endswith(f"@{SHA}")
    inputs, _ = SOURCE.interface(job["uses"].split("/")[-1].split(".")[0])
    assert set(job.get("with", {})) <= inputs


def stand_in(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the stand-in gh."""
    return subprocess.run([str(folder / "gh"), *args], capture_output=True, text=True, check=False)


def test_the_stand_in_gh_answers_the_issue_list_only(tmp_path: Path) -> None:
    """Any other question fails, so no call reads GitHub by chance."""
    ch.write_gh(tmp_path, (ORPHAN,))
    listed = stand_in(tmp_path, "api", "repos/o/r/issues?state=all&per_page=100", "--paginate")
    assert [item["title"] for item in json.loads(listed.stdout)] == [ORPHAN]
    assert stand_in(tmp_path, "auth", "token").returncode == 0
    assert stand_in(tmp_path, "api", "repos/o/r/releases").returncode == 1


@pytest.mark.parametrize(("title", "code"), [(OWNED, 0), (ORPHAN, 1)])
def test_the_caller_manifest_owns_one_title(tmp_path: Path, title: str, code: int) -> None:
    """The real issues-sync reads the manifest of the harness with the stand-in gh."""
    caller, tools = tmp_path / "caller", tmp_path / "bin"
    caller.mkdir()
    tools.mkdir()
    ch.render(SOURCE, caller, SHA, "o/second")
    ch.write_gh(tools, (title,))
    command = [sys.executable, str(ch.ROOT / "scripts" / "issues-sync.py"), "--yaml", "docs/issues.yml"]
    done = subprocess.run(
        [*command, "--validate-only", "--fail-on-orphans", "--repo", "o/second"],
        cwd=caller, env={**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True, text=True, check=False,
    )
    assert done.returncode == code, done.stdout + done.stderr


def runs(monkeypatch: pytest.MonkeyPatch, silent: str = "") -> list[tuple[str, str]]:
    """Replace the local runner: every call ends as expected. Return each actor and its gh."""
    seen: list[tuple[str, str]] = []
    real = subprocess.run

    def fake(command: list[str], env: dict[str, str] | None = None, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if command[0] == "git":
            return real(command, env=env, **kwargs)
        actor = command[command.index("--actor") + 1] if "--actor" in command else ""
        first = Path((env or os.environ)["PATH"].split(os.pathsep)[0]) / "issues.json"
        seen.append((actor, first.read_text(encoding="utf-8") if first.is_file() else ""))
        workflow = ch.yaml.safe_load((Path(command[command.index("--root") + 1]) / command[2]).read_text())
        out = "".join(
            f"{'ok' if name.endswith('-pass') else 'FAILED'}: {name} / x (1 s)\n"
            for name in workflow["jobs"]
            if name != "verdict"
        )
        return subprocess.CompletedProcess(command, 0, stdout="" if actor == silent and actor else out, stderr="")

    monkeypatch.setattr(ch.subprocess, "run", fake)
    return seen


@pytest.fixture(name="folder")
def rendered(tmp_path: Path) -> Path:
    """The rendered caller."""
    ch.render(SOURCE, tmp_path, SHA, "o/second")
    return tmp_path


def test_a_local_run_covers_each_group(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """One run per actor and issue list."""
    seen = runs(monkeypatch)
    assert ch.run_local(SOURCE, folder) == 0
    assert len(seen) == len(ch.groups(SOURCE))
    assert ("", "") in seen
    assert (BOT, "") in seen
    assert any(ORPHAN in text for actor, text in seen if actor == BOT)


def test_a_group_without_a_result_fails(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """The other groups do not cover for it (CI-035)."""
    runs(monkeypatch, silent=BOT)
    assert ch.run_local(SOURCE, folder) == 1
