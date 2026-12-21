"""A plan that cannot work stops before the server starts."""

from __future__ import annotations

import json
from pathlib import Path

import mock_api
import pytest

TEXT = {"method": "GET", "path": "/text", "responses": [{"status": 200, "text": "hi"}]}


@pytest.mark.parametrize(
    "plan",
    [
        {},
        {"routes": []},
        {"routes": [TEXT, TEXT]},
        {"routes": [{"method": "GET", "path": "/x"}]},
        {"routes": [{"method": "GET", "path": "/x", "responses": [{"drop": True}]}]},
        {"routes": [{"method": "GET", "path": "/x", "responses": [{}, {"status": 200}]}]},
        {"routes": [{"path": "/x"}]},
    ],
)
def test_a_plan_that_cannot_work_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: object) -> None:
    """A route that only fails would never let the client end."""
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    assert mock_api.main(["verify", "--plan", str(tmp_path / "plan.json"), "--log", str(tmp_path / "log")]) == 1
    assert "the plan cannot be used" in capsys.readouterr().out
