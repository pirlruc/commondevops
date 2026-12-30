"""What a run of upload_scans.py returns for each answer (CMN-SCANUPLOAD-001)."""

from __future__ import annotations

from pathlib import Path

import pytest
import upload_scans
from test_upload_scans_run import installed, options, reports_folder


@pytest.fixture
def oidc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the job an identity token request and no Cloudflare token."""
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.example/?x=1")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-bearer")
    monkeypatch.delenv("CF_ACCESS_CLIENT_ID", raising=False)
    monkeypatch.delenv("CF_ACCESS_CLIENT_SECRET", raising=False)


@pytest.mark.parametrize(
    "url", ["http://dojo.example", "https://dojo.example/?a=1", "https://x#y", "dojo"]
)
def test_run_refuses_an_address_that_is_not_plain_https(
    tmp_path: Path, url: str
) -> None:
    assert upload_scans.run(options(reports_folder(tmp_path), url)) == 2


@pytest.mark.parametrize("name", ["missing", "empty"])
def test_run_fails_without_a_report(tmp_path: Path, name: str) -> None:
    (tmp_path / "empty").mkdir()
    assert upload_scans.run(options(tmp_path / name)) == 1


@pytest.mark.usefixtures("oidc_env")
def test_run_fails_on_a_refusal_and_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = installed(monkeypatch, [403, 201])
    assert upload_scans.run(options(reports_folder(tmp_path))) == 1
    assert len(fake.calls) == 3


@pytest.mark.usefixtures("oidc_env")
@pytest.mark.parametrize("status", [0, 502, 530])
def test_run_warns_and_stops_when_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    fake = installed(monkeypatch, [status])
    assert upload_scans.run(options(reports_folder(tmp_path))) == 0
    assert len(fake.calls) == 2


@pytest.mark.usefixtures("oidc_env")
def test_run_skips_a_report_that_is_too_large(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = reports_folder(tmp_path)
    monkeypatch.setattr(upload_scans, "MAX_BYTES", 1)
    fake = installed(monkeypatch, [201])
    (folder / "common-secrets-sast-results" / "gitleaks.json").write_text(
        "x", encoding="utf-8"
    )
    assert (upload_scans.run(options(folder)), len(fake.calls)) == (1, 2)
