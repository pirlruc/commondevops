"""Start the mock server and call it, for the tests of mock_api."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

import mock_api

PLAN = {
    "routes": [
        {
            "method": "post",
            "path": "/token",
            "responses": [
                {"drop": True},
                {"status": 429, "headers": {"Retry-After": "0.2"}},
                {"status": 200, "json": {"token": "made-up"}},
            ],
        },
        {"method": "GET", "path": "/text", "responses": [{"status": 200, "text": "hi"}]},
    ]
}


def start(folder: Path) -> tuple[Path, int]:
    """Start the server and return the folder and the port, which is open at once."""
    (folder / "plan.json").write_text(json.dumps(PLAN))
    server = mock_api.Server(0, mock_api.read_plan(folder / "plan.json"), folder / "log")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return folder, server.server_port


def ask(port: int, method: str, path: str, body: str | None = None) -> tuple[int, str]:
    """Send one request. A dropped connection has status 0."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, response.read().decode()
    except (http.client.HTTPException, ConnectionError):
        return 0, ""
    finally:
        connection.close()


def verdict(folder: Path) -> int:
    """Judge the log."""
    return mock_api.main(["verify", "--plan", str(folder / "plan.json"), "--log", str(folder / "log")])
