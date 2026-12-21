"""Inputs with which the outsider test would prove nothing."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import check_tenant_outsider as outsider
import pytest
from tenant_api import Api, check, running_api


@pytest.fixture(name="api")
def fixture_api(tmp_path: Path) -> Iterator[Path]:
    """Start the API."""
    with running_api(tmp_path) as folder:
        yield folder


@pytest.mark.parametrize(
    ("open_routes", "message"),
    [
        ("GET /health", "is not 'METHOD /path: reason'"),
        ("GET /gone: old", "GET /gone is not in the document"),
        ("GET /health: ", "is not 'METHOD /path: reason'"),
    ],
)
def test_an_open_route_needs_a_reason(api: Path, capsys: pytest.CaptureFixture[str], open_routes: str, message: str) -> None:
    """A route that left the document leaves the list too."""
    assert check(api, open_routes) == 1
    assert message in capsys.readouterr().out


def test_all_routes_open_is_not_a_pass(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Nothing would be tested (CI-035)."""
    routes = outsider.documented_routes(api / "openapi.yaml")
    assert check(api, "\n".join(f"{route}: reason" for route in routes)) == 1
    assert "every route is open" in capsys.readouterr().out


def test_only_a_local_stack_is_called(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The outsider also calls DELETE."""
    assert check(api, url="https://api.example.com") == 1
    assert "is not on this machine" in capsys.readouterr().out
    assert not Api.seen


@pytest.mark.parametrize(
    ("seeds", "message"),
    [
        ({"member": {"a": "b"}}, "no headers for the outsider"),
        ({"outsider": {"a": "b"}}, "no headers for the member"),
        ({"outsider": {"a": "b"}, "member": {"a": "b"}}, "same headers"),
    ],
)
def test_both_identities_are_needed(api: Path, capsys: pytest.CaptureFixture[str], seeds: object, message: str) -> None:
    """Without the member a wrong URL looks like a pass."""
    (api / "seeds.json").write_text(json.dumps(seeds))
    assert check(api) == 1
    assert message in capsys.readouterr().out


def test_a_path_in_another_file_fails(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Its routes would be left out in silence."""
    paths = {"/health": {"get": {}}, "/tenants/{tenantId}": {"$ref": "tenant.yaml"}}
    (api / "openapi.yaml").write_text(json.dumps({"paths": paths}))
    assert check(api) == 1
    assert "/tenants/{tenantId} is a $ref" in capsys.readouterr().out
    assert not Api.seen


def test_a_document_without_routes_and_a_stopped_stack_fail(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Both end with a message and not with a traceback."""
    assert check(api, url="http://127.0.0.1:1") == 1
    (api / "openapi.yaml").write_text("")
    assert check(api) == 1
    assert "documents no route" in capsys.readouterr().out
