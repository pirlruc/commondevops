"""Tests for the helpers of upload_scans.py (CMN-SCANUPLOAD-001)."""

from __future__ import annotations

from pathlib import Path

import pytest
import upload_scans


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


@pytest.fixture
def oidc_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the job an identity token request."""
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.example/?x=1")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-bearer")


def test_reports_are_found_by_name(tmp_path: Path) -> None:
    folder = reports_folder(tmp_path)
    for sub in ("kics-out", "other"):
        (folder / sub).mkdir()
        (folder / sub / "results.json").write_text("{}", encoding="utf-8")
    names = [upload_scans.title(folder, path) for path in upload_scans.reports(folder)]
    assert names == [
        "common-secrets-sast-results/gitleaks.json",
        "common-secrets-sast-results/semgrep.json",
        "kics-out/results.json",
    ]


def test_scan_types() -> None:
    kinds = [
        upload_scans.scan_type(Path(name))
        for name in ("kics-x/results.json", "x/TRIVY.SARIF", "a/b.txt")
    ]
    assert kinds == ["KICS Scan", "SARIF", ""]


def test_parse_reads_every_option(tmp_path: Path) -> None:
    got = upload_scans.parse(
        [str(tmp_path), "--url", "https://a.example/", "--product", "o/r"]
    )
    assert got == upload_scans.Options(
        tmp_path, "https://a.example", "o/r", "Research and Development", "ci"
    )


def test_identity_needs_the_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ACTIONS_ID_TOKEN_REQUEST_URL", raising=False)
    with pytest.raises(SystemExit, match="id-token: write"):
        upload_scans.identity("https://a.example/api/v2/reimport-scan/")


@pytest.mark.usefixtures("oidc_env")
def test_identity_fails_on_an_error_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(upload_scans, "curl", lambda *_: (500, ""))
    with pytest.raises(SystemExit, match="no identity token"):
        upload_scans.identity("https://a.example/api/v2/reimport-scan/")


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("common-infra-lint-results/zizmor.sarif", "SARIF"),
        ("audit/pip-audit.json", "pip-audit Scan"),
        ("quality-security-artifacts/pip_audit.json", "pip-audit Scan"),
        ("quality-security-artifacts/bandit.json", "Bandit Scan"),
        ("mobsf/mobsf.json", "Mobsfscan Scan"),
    ],
)
def test_scan_type_of_a_scanner_report(name: str, kind: str) -> None:
    assert upload_scans.scan_type(Path(name)) == kind


@pytest.mark.parametrize(
    "name",
    [
        "x/mobsf.sarif",
        "x/osv.sarif",
        "x/pip_audit.stderr",
        "x/bandit.txt",
        "x/other.sarif",
        "x/results.json",
    ],
)
def test_a_file_of_another_name_is_not_sent(name: str) -> None:
    assert upload_scans.scan_type(Path(name)) == ""


@pytest.mark.parametrize(
    "name",
    ["a/sbom-cdx.json", "a/sbom.cdx.json", "a/app.cdx.json", "a/App-Release.CDX.JSON"],
)
def test_a_cyclonedx_sbom_is_sent(name: str) -> None:
    assert upload_scans.scan_type(Path(name)) == "CycloneDX Scan"


@pytest.mark.parametrize(
    "name", ["a/sbom.spdx.json", "a/sbom-spdx.json", "a/cdx.json", "a/app.cdx.xml"]
)
def test_another_sbom_file_is_not_sent(name: str) -> None:
    assert upload_scans.scan_type(Path(name)) == ""


def test_the_dockle_report_is_sent() -> None:
    path = Path("published-ci-lint-alpine-dockle/dockle.json")
    assert upload_scans.scan_type(path) == "Dockle Scan"
