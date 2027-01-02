"""The downloaded reports and the identity request, for the tests of upload_scans."""

from __future__ import annotations

from pathlib import Path

import pytest
from script_testing import set_env, write_files

REPORTS = {"gitleaks.json": "[]", "semgrep.json": "{}", "notes.txt": "x"}


def reports_folder(tmp_path: Path) -> Path:
    """Return a downloaded-artifacts folder with two reports and one other file."""
    folder = tmp_path / "reports"
    write_files(folder / "common-secrets-sast-results", REPORTS)
    return folder


@pytest.fixture
def oidc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the job an identity token request and no Cloudflare token."""
    set_env(monkeypatch, ACTIONS_ID_TOKEN_REQUEST_URL="https://token.example/?x=1", ACTIONS_ID_TOKEN_REQUEST_TOKEN="request-bearer")
    monkeypatch.delenv("CF_ACCESS_CLIENT_ID", raising=False)
    monkeypatch.delenv("CF_ACCESS_CLIENT_SECRET", raising=False)
