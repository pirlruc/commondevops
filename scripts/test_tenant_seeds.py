"""Seed files of version 2 with which the outsider test would prove less than it says."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from tenant_api import ANNA, BERTA, CARL, DELETE, DORA, check, running_api, seed


@pytest.fixture(name="api")
def fixture_api(tmp_path: Path) -> Iterator[Path]:
    """Start the API."""
    with running_api(tmp_path) as folder:
        yield folder


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"version": 3}, "has version 3"),
        ({"owner": "emil"}, "the owner of the seed file is not one of its identities"),
        ({"identities": {"anna": ANNA}}, "names nobody but the owner"),
        ({"identities": {"anna": ANNA, "berta": {}}}, "no headers for berta"),
        ({"identities": {"anna": ANNA, "berta": ANNA}}, "same headers for berta"),
        ({"identities": {"anna": ANNA, "dora": {**DORA, "denied": []}}}, "empty list of denied routes"),
        ({"identities": {"anna": ANNA, "dora": {**DORA, "denied": ["GET /health"]}}}, "dora is denied GET /health, which is open"),
        ({"identities": {"anna": ANNA, "carl": {**CARL, "params": {"tenantId": "2", "noteId": "8"}}}}, "carl owns every route"),
        ({"identities": {"anna": ANNA, "dora": {**BERTA, "deny": [DELETE]}}}, "the identity dora has the unknown key deny"),
        ({"roles": {}}, "the seed file has the unknown key roles"),
    ],
)
def test_a_file_that_tests_nothing_fails(api: Path, capsys: pytest.CaptureFixture[str], changes: dict[str, Any], message: str) -> None:
    """A typing error must not switch a test off (CI-035)."""
    seed(api, **changes)
    assert check(api) == 1
    assert message in capsys.readouterr().out
