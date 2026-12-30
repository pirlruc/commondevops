"""Tests for the run of upload_scans.py with curl replaced (CMN-SCANUPLOAD-001)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import upload_scans

TOKEN = "oidc-token-value"
AUDIENCE = "&audience=https%3A%2F%2Fdojo.example%2Fapi%2Fv2%2Freimport-scan%2F"


def reports_folder(tmp_path: Path) -> Path:
    """Return a downloaded-artifacts folder with two reports and one other file."""
    folder = tmp_path / "reports" / "common-secrets-sast-results"
    folder.mkdir(parents=True)
    for name, text in (
        ("gitleaks.json", "[]"),
        ("semgrep.json", "{}"),
        ("notes.txt", "x"),
    ):
        (folder / name).write_text(text, encoding="utf-8")
    return folder.parent


def options(folder: Path, url: str = "https://dojo.example") -> upload_scans.Options:
    """Return the options of one run."""
    return upload_scans.Options(
        folder, url, "pirlruc/repo", "Research and Development", "ci"
    )


@pytest.fixture
def oidc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the job an identity token request and no Cloudflare token."""
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.example/?x=1")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-bearer")
    monkeypatch.delenv("CF_ACCESS_CLIENT_ID", raising=False)
    monkeypatch.delenv("CF_ACCESS_CLIENT_SECRET", raising=False)


class FakeCurl:
    """Answer the identity request, then each upload with the next planned status."""

    def __init__(self, statuses: list[int]) -> None:
        """Keep the planned upload statuses."""
        self.statuses = statuses
        self.calls: list[tuple[str, dict[str, str], tuple[str, ...]]] = []

    def __call__(
        self, url: str, headers: dict[str, str], *opts: str
    ) -> tuple[int, str]:
        """Record one request and return its planned answer."""
        self.calls.append((url, headers, opts))
        if url.startswith("https://token.example"):
            return 200, json.dumps({"value": TOKEN})
        status = self.statuses.pop(0)
        return status, "" if status else "curl: (7) Failed to connect"


def installed(monkeypatch: pytest.MonkeyPatch, statuses: list[int]) -> FakeCurl:
    """Replace curl with a fake that answers with the statuses."""
    fake = FakeCurl(statuses)
    monkeypatch.setattr(upload_scans, "curl", fake)
    return fake


@pytest.mark.usefixtures("oidc_env")
def test_run_asks_for_a_token_of_the_import_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = installed(monkeypatch, [201, 201])
    assert upload_scans.run(options(reports_folder(tmp_path))) == 0
    assert fake.calls[0][0].endswith(AUDIENCE)
    assert fake.calls[0][1] == {"Authorization": "Bearer request-bearer"}


@pytest.mark.usefixtures("oidc_env")
def test_run_uploads_each_report_with_the_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = installed(monkeypatch, [201, 201])
    upload_scans.run(options(reports_folder(tmp_path)))
    url, headers, opts = fake.calls[1]
    assert (url, headers) == (
        "https://dojo.example/api/v2/reimport-scan/",
        {"Authorization": f"Bearer {TOKEN}"},
    )
    assert {
        "product_name=pirlruc/repo",
        "test_title=common-secrets-sast-results/gitleaks.json",
    } <= set(opts)


@pytest.mark.usefixtures("oidc_env")
def test_no_token_is_an_argument(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = installed(monkeypatch, [201, 201])
    upload_scans.run(options(reports_folder(tmp_path)))
    assert not [part for _, _, opts in fake.calls for part in opts if TOKEN in part]


@pytest.mark.usefixtures("oidc_env")
def test_run_sends_the_access_token_when_both_parts_are_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CF_ACCESS_CLIENT_ID", "cf-id")
    monkeypatch.setenv("CF_ACCESS_CLIENT_SECRET", "cf-secret")
    fake = installed(monkeypatch, [200, 200])
    assert upload_scans.run(options(reports_folder(tmp_path))) == 0
    assert fake.calls[1][1]["CF-Access-Client-Secret"] == "cf-secret"


@pytest.mark.usefixtures("oidc_env")
def test_run_refuses_half_an_access_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CF_ACCESS_CLIENT_ID", "cf-id")
    with pytest.raises(SystemExit, match="or neither"):
        upload_scans.run(options(reports_folder(tmp_path)))
