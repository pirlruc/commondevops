"""The outsider test calls a real server on this machine."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from tenant_api import SEEDS, Api, check, running_api


@pytest.fixture(name="api")
def fixture_api(tmp_path: Path) -> Iterator[Path]:
    """Start the API."""
    with running_api(tmp_path) as folder:
        yield folder


def test_an_api_that_checks_the_tenant_passes(api: Path) -> None:
    """The member reads first, and each request has its seeds."""
    assert check(api) == 0
    assert Api.seen == [
        "member GET /v1/tenants/a%20b/notes",
        "outsider GET /v1/tenants/a%20b/notes",
        'outsider POST /v1/tenants/a%20b/notes?dry=1 {"text": "x"}',
        "outsider DELETE /v1/tenants/a%20b/notes/7",
    ]


@pytest.mark.parametrize(
    ("status", "hint"),
    [(200, "answers an outsider with 200"), (302, "with 302"), (401, "signed-in user of another tenant"), (422, "valid body")],
)
def test_any_other_answer_fails(api: Path, capsys: pytest.CaptureFixture[str], status: int, hint: str) -> None:
    """A redirect is not a refusal, and is not followed."""
    Api.answers = {("outsider", "DELETE"): status}
    assert check(api) == 1
    out = capsys.readouterr().out
    assert "DELETE /tenants/{tenantId}/notes/{noteId} answers an outsider" in out
    assert hint in out


def test_a_seed_that_is_not_real_fails(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """404 for everybody proves nothing."""
    Api.answers = {("member", "GET"): 404}
    assert check(api) == 1
    assert "answers the member with 404" in capsys.readouterr().out


def test_a_route_without_a_seed_fails(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The other routes are still called."""
    (api / "seeds.json").write_text(json.dumps({**SEEDS, "params": {"tenantId": "1"}}))
    assert check(api) == 1
    assert "DELETE /tenants/{tenantId}/notes/{noteId} has no seed for noteId" in capsys.readouterr().out
    assert len(Api.seen) == 3
