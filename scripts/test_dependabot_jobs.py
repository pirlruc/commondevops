"""A job is not skipped as a whole when Dependabot lacks nothing that it needs (CI-024)."""

from __future__ import annotations

from typing import Any

import actions_expr
import pytest
import yaml
from release_steps import WORKFLOWS

BOT, PERSON = "dependabot[bot]", "maintainer"


def job(name: str, job_id: str) -> dict[str, Any]:
    """Return one job of a workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))["jobs"][job_id])


def value(source: str, login: str, **contexts: Any) -> Any:
    """Evaluate a condition or a ``${{ }}`` value for a pull request by ``login``."""
    text = source.strip().removeprefix("${{").removesuffix("}}")
    github = {"event": {"pull_request": {"user": {"login": login}}}}
    return actions_expr.evaluate(text, {"github": github, **contexts})


@pytest.mark.parametrize("login", [BOT, PERSON])
@pytest.mark.parametrize("wanted", [True, False])
def test_codeql_runs_for_every_author(login: str, wanted: bool) -> None:
    """A pull request run can upload its results with the job token."""
    condition = job("common-codeql.yml", "analyze")["if"]
    assert bool(value(condition, login, inputs={"run_codeql": wanted})) is wanted
