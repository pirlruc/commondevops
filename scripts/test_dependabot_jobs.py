"""A job is not skipped as a whole when Dependabot lacks nothing that it needs (CI-024)."""

from __future__ import annotations

import pytest
from dependabot_conditions import BOT, PERSON, job, value


@pytest.mark.parametrize("login", [BOT, PERSON])
@pytest.mark.parametrize("wanted", [True, False])
def test_codeql_runs_for_every_author(login: str, wanted: bool) -> None:
    """A pull request run can upload its results with the job token."""
    condition = job("common-codeql.yml", "analyze")["if"]
    assert bool(value(condition, login, inputs={"run_codeql": wanted})) is wanted
