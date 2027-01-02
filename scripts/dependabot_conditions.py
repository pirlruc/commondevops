"""Test helper: read jobs and steps, and evaluate their conditions for an author."""

from __future__ import annotations

from typing import Any

import actions_expr
import yaml
from release_steps import WORKFLOWS

BOT, PERSON = "dependabot[bot]", "maintainer"
CONTRACT = "common-client-contract.yml"


def job(name: str, job_id: str) -> dict[str, Any]:
    """Return one job of a workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))["jobs"][job_id])


def value(source: str, login: str, **contexts: Any) -> Any:
    """Evaluate a condition or a ``${{ }}`` value for a pull request by ``login``."""
    text = source.strip().removeprefix("${{").removesuffix("}}")
    github = {"event": {"pull_request": {"user": {"login": login}}}}
    return actions_expr.evaluate(text, {"github": github, **contexts})


def contract_step(name: str) -> dict[str, Any]:
    """Return the step of the contract job whose name starts with ``name``."""
    return next(item for item in job(CONTRACT, "contract")["steps"] if item.get("name", "").startswith(name))
