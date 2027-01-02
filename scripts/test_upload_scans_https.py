"""upload_scans.py with the real curl against a local HTTPS server (CMN-SCANUPLOAD-001)."""

from __future__ import annotations

import http.server
import json
import ssl
import subprocess
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import ClassVar

import pytest
import upload_scans
from script_testing import set_env, write_files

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
    request = "openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost"
    names = ["-addext", "subjectAltName=DNS:localhost", "-keyout", str(key), "-out", str(cert)]
    subprocess.run([*request.split(), *names], check=True, capture_output=True)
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
    set_env(
        monkeypatch,
        CURL_CA_BUNDLE=str(cert),
        ACTIONS_ID_TOKEN_REQUEST_URL=f"{base}/token?api-version=2.0",
        ACTIONS_ID_TOKEN_REQUEST_TOKEN="request-bearer",
        CF_ACCESS_CLIENT_ID="cf-id",
        CF_ACCESS_CLIENT_SECRET="cf-secret",
    )
    _Handler.seen, _Handler.upload_status = [], 201
    yield base
    server.shutdown()


@pytest.fixture
def upload(tmp_path: Path, https_server: str) -> Callable[..., int]:
    """Upload a folder with two reports, by default to the local server."""
    folder = tmp_path / "reports" / "common-secrets-sast-results"
    write_files(folder, {"gitleaks.json": "[]", "semgrep.json": "{}"})

    def run(url: str = https_server, product: str = "pirlruc/repo") -> int:
        return upload_scans.main([str(folder.parent), "--url", url, "--product", product])

    return run


@pytest.mark.parametrize(("status", "code"), [(201, 0), (403, 1)])
def test_an_accepting_and_a_refusing_server(upload: Callable[..., int], status: int, code: int) -> None:
    _Handler.upload_status = status
    assert upload() == code
    assert [path.split("&")[0] for path, _, _ in _Handler.seen] == [
        "/token?api-version=2.0",
        "/api/v2/reimport-scan/",
        "/api/v2/reimport-scan/",
    ]


def test_the_upload_carries_the_tokens_as_headers(upload: Callable[..., int]) -> None:
    upload()
    _, headers, body = _Handler.seen[1]
    assert (headers["Authorization"], headers["CF-Access-Client-Id"]) == (f"Bearer {TOKEN}", "cf-id")
    assert b'name="scan_type"\r\n\r\nGitleaks Scan' in body


def test_a_server_that_does_not_answer_gives_a_warning(
    upload: Callable[..., int], https_server: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upload(url="https://localhost:9", product="o/r") == 0
    assert "::warning::the findings server did not answer" in capsys.readouterr().out
    assert next(path for path, _, _ in _Handler.seen).startswith("/token")
    assert https_server.startswith("https://localhost:")
