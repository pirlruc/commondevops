"""upload_scans.py with the real curl against a local HTTPS server (CMN-SCANUPLOAD-001)."""

from __future__ import annotations

import http.server
import json
import ssl
import subprocess
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

import pytest
import upload_scans

TOKEN = "oidc-token-value"


class _Handler(http.server.BaseHTTPRequestHandler):
    """Answer the token request and the upload, and remember what arrived."""

    seen: ClassVar[list[tuple[str, dict[str, str], bytes]]] = []
    upload_status: ClassVar[int] = 201

    def do_GET(self) -> None:
        """Answer the identity token request."""
        self._record(b"")
        self._answer(200, json.dumps({"value": TOKEN}).encode())

    def do_POST(self) -> None:
        """Answer an upload with the planned status."""
        length = int(self.headers.get("Content-Length", "0"))
        self._record(self.rfile.read(length))
        self._answer(_Handler.upload_status, b"{}")

    def _record(self, body: bytes) -> None:
        _Handler.seen.append((self.path, dict(self.headers.items()), body))

    def _answer(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        """Keep the test output quiet."""
        return


def certificate(folder: Path) -> tuple[Path, Path]:
    """Write a self-signed certificate for localhost and return it with its key."""
    cert, key = folder / "cert.pem", folder / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
        ]
        + [
            "-addext",
            "subjectAltName=DNS:localhost",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


@pytest.fixture
def https_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve HTTPS on localhost with a certificate that curl trusts through CURL_CA_BUNDLE."""
    cert, key = certificate(tmp_path)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"https://localhost:{server.server_address[1]}"
    for name, value in (
        ("CURL_CA_BUNDLE", str(cert)),
        ("ACTIONS_ID_TOKEN_REQUEST_URL", f"{base}/token?api-version=2.0"),
        ("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-bearer"),
        ("CF_ACCESS_CLIENT_ID", "cf-id"),
        ("CF_ACCESS_CLIENT_SECRET", "cf-secret"),
    ):
        monkeypatch.setenv(name, value)
    _Handler.seen = []
    yield base
    server.shutdown()


def reports(tmp_path: Path) -> str:
    """Return a folder with two reports, as download-artifact writes it."""
    folder = tmp_path / "reports" / "common-secrets-sast-results"
    folder.mkdir(parents=True)
    (folder / "gitleaks.json").write_text("[]", encoding="utf-8")
    (folder / "semgrep.json").write_text("{}", encoding="utf-8")
    return str(folder.parent)


@pytest.mark.parametrize(("status", "code"), [(201, 0), (403, 1)])
def test_an_accepting_and_a_refusing_server(
    tmp_path: Path, https_server: str, status: int, code: int
) -> None:
    _Handler.upload_status = status
    assert (
        upload_scans.main(
            [reports(tmp_path), "--url", https_server, "--product", "pirlruc/repo"]
        )
        == code
    )
    assert [path.split("&")[0] for path, _, _ in _Handler.seen] == [
        "/token?api-version=2.0",
        "/api/v2/reimport-scan/",
        "/api/v2/reimport-scan/",
    ]


def test_the_upload_carries_the_tokens_as_headers(
    tmp_path: Path, https_server: str
) -> None:
    _Handler.upload_status = 201
    upload_scans.main(
        [reports(tmp_path), "--url", https_server, "--product", "pirlruc/repo"]
    )
    _, headers, body = _Handler.seen[1]
    assert (headers["Authorization"], headers["CF-Access-Client-Id"]) == (
        f"Bearer {TOKEN}",
        "cf-id",
    )
    assert b'name="scan_type"\r\n\r\nGitleaks Scan' in body


def test_a_server_that_does_not_answer_gives_a_warning(
    tmp_path: Path, https_server: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        upload_scans.main(
            [reports(tmp_path), "--url", "https://localhost:9", "--product", "o/r"]
        )
        == 0
    )
    assert "::warning::the findings server did not answer" in capsys.readouterr().out
    assert next(path for path, _, _ in _Handler.seen).startswith("/token")
    assert https_server.startswith("https://localhost:")
