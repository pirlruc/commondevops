"""The guardrails action reads the pinned commit and refuses an empty token.

The first step runs against a real repository with a gitlink. The checkout after
it is the public action, so only the values that it gets are tested.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from local_repos import repository

ACTION = Path(__file__).resolve().parents[1] / ".github/actions/checkout-guardrails/action.yml"
PIN = "b" * 40


def read(tmp_path: Path, **values: str) -> tuple[int, str, str]:
    """Run the first step in a caller that pins ``docs/guardrails``."""
    root = tmp_path / "caller"
    if not root.exists():
        repository(root, {"README.md": "x", "docs/guardrails/placeholder": ""})
        subprocess.run(["git", "rm", "-q", "--cached", "docs/guardrails/placeholder"], cwd=root, check=True)
        subprocess.run(["git", "update-index", "--add", "--cacheinfo", f"160000,{PIN},docs/guardrails"], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", "commit", "-qm", "c"], cwd=root, check=True)
    output = tmp_path / "output"
    output.touch()
    step = yaml.safe_load(ACTION.read_text())["runs"]["steps"][0]
    env = {
        "PATH": "/usr/bin:/bin", "GITHUB_OUTPUT": str(output), "ROOT": "caller", "SUBMODULE": "docs/guardrails",
        "HAS_TOKEN": "true", "SECRET_NAME": "THE_SECRET", **values,
    }
    done = subprocess.run(["bash", "-c", step["run"]], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    return done.returncode, done.stdout + done.stderr, output.read_text()


def test_the_commit_comes_from_the_gitlink(tmp_path: Path) -> None:
    """The empty folder of the caller checkout is removed."""
    code, _, output = read(tmp_path)
    assert (code, output) == (0, f"sha={PIN}\n")
    assert not (tmp_path / "caller/docs/guardrails").exists()


@pytest.mark.parametrize(
    ("values", "message"),
    [({"HAS_TOKEN": "false"}, "Pass the secret THE_SECRET. A pull request of Dependabot"), ({"SUBMODULE": "README.md"}, "not a submodule")],
)
def test_a_wrong_call_fails_with_the_reason(tmp_path: Path, values: dict[str, str], message: str) -> None:
    """Nothing is removed and no commit is written."""
    code, log, output = read(tmp_path, **values)
    assert (code, output) == (1, "")
    assert message in log
    assert (tmp_path / "caller/docs").exists()


def test_the_token_is_not_kept_or_printed() -> None:
    """The checkout stores no credential, and the script sees only whether a token is there."""
    first, second = yaml.safe_load(ACTION.read_text())["runs"]["steps"]
    assert second["with"]["persist-credentials"] is False
    assert "inputs.token }}" not in str(first)
