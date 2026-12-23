"""Version 2 of the seed file: other tenants, nested identifiers, and roles (APP-TENANT-002)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from tenant_api import ANNA, CARL, DELETE, DORA, Api, check, running_api, seed


def allowed(user: str, method: str, path: str) -> bool:
    """Anna owns note 7 of tenant 1. Dora may only read there, and carl owns tenant 2."""
    if user == "carl":
        return path == "/v1/tenants/2/notes"
    return path.startswith("/v1/tenants/1/") and (user == "anna" or (user == "dora" and method == "GET"))


@pytest.fixture(name="api")
def fixture_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Start an API with these rules."""
    monkeypatch.setattr(Api, "decide", staticmethod(lambda user, method, path: 200 if allowed(user, method, path) else 404))
    with running_api(tmp_path) as folder:
        yield folder


def test_every_identity_is_refused_where_it_has_to_be(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Carl sends the note of anna below his own tenant, and dora calls only what her role must not."""
    seed(api)
    assert check(api) == 0
    assert "4 routes as berta, carl, dora" in capsys.readouterr().out
    assert [line for line in Api.seen if line.startswith(("carl", "dora"))] == [
        "carl GET /v1/tenants/2/notes",
        "carl GET /v1/tenants/2/notes/7",
        "carl DELETE /v1/tenants/2/notes/7",
        "dora GET /v1/tenants/1/notes",
        "dora GET /v1/tenants/1/notes/7",
        "dora DELETE /v1/tenants/1/notes/7",
    ]


@pytest.mark.parametrize(
    ("user", "method", "path", "message"),
    [
        ("carl", "GET", "/v1/tenants/2/notes/7", "GET /tenants/{tenantId}/notes/{noteId} answers carl with 200"),
        ("dora", "DELETE", "/v1/tenants/1/notes/7", f"{DELETE} answers dora with 200"),
        ("berta", "POST", "/v1/tenants/1/notes", "POST /tenants/{tenantId}/notes answers berta with 200"),
    ],
)
def test_a_missing_check_is_found(
    api: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, user: str, method: str, path: str, message: str
) -> None:
    """One hole in the API gives one line."""

    def decide(who: str, how: str, where: str) -> int:
        return 200 if (who, how, where) == (user, method, path) or allowed(who, how, where) else 404

    monkeypatch.setattr(Api, "decide", staticmethod(decide))
    seed(api)
    assert check(api) == 1
    errors = [line for line in capsys.readouterr().out.splitlines() if line.startswith("::error::")]
    assert len(errors) == 1
    assert message in errors[0]


def test_a_tenant_that_is_not_real_proves_nothing(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Tenant 3 answers 404 for everything."""
    seed(api, identities={"anna": ANNA, "carl": {**CARL, "params": {"tenantId": "3"}}})
    assert check(api) == 1
    assert f"{DELETE} has no GET that proves /tenants/3 to carl" in capsys.readouterr().out


def test_a_role_that_cannot_sign_in_proves_nothing(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An unknown user is refused everywhere."""
    seed(api, identities={"anna": ANNA, "dora": {**DORA, "headers": {"X-User": "nobody"}}})
    assert check(api) == 1
    assert "no GET answers dora, so its refusals do not come from its role" in capsys.readouterr().out
