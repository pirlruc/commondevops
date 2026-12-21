"""Start the mock server and call it, for the tests of mock_api."""

from __future__ import annotations

import http.client
import json
import threading
import time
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


def start(tmp_path: Path) -> tuple[Path, int]:
    """Run the server the way the action does."""
    (tmp_path / "plan.json").write_text(json.dumps(PLAN))
    paths = ["--plan", str(tmp_path / "plan.json"), "--log", str(tmp_path / "log"), "--url-file", str(tmp_path / "url")]
    threading.Thread(target=mock_api.main, args=(["serve", *paths],), daemon=True).start()
    for _ in range(100):
        if (tmp_path / "url").exists() and (tmp_path / "url").read_text().endswith("\n"):
            break
        time.sleep(0.02)
    return tmp_path, int((tmp_path / "url").read_text().strip().rsplit(":", 1)[1])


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
