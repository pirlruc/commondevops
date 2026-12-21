"""The mock fails on purpose, and tells a client that retries from one that does not."""

from __future__ import annotations

import http.client
import json
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import mock_api
import pytest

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


@pytest.fixture
def mock(tmp_path: Path) -> Iterator[tuple[Path, int]]:
    """Run the server the way the action does."""
    (tmp_path / "plan.json").write_text(json.dumps(PLAN))
    paths = ["--plan", str(tmp_path / "plan.json"), "--log", str(tmp_path / "log"), "--url-file", str(tmp_path / "url")]
    threading.Thread(target=mock_api.main, args=(["serve", *paths],), daemon=True).start()
    for _ in range(100):
        if (tmp_path / "url").exists() and (tmp_path / "url").read_text().endswith("\n"):
            break
        time.sleep(0.02)
    yield tmp_path, int((tmp_path / "url").read_text().strip().rsplit(":", 1)[1])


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


def test_a_client_that_retries_passes(mock: tuple[Path, int]) -> None:
    """It gets each response in order, and the last one again."""
    folder, port = mock
    assert ask(port, "GET", "/text?x=1") == (200, "hi")
    assert ask(port, "POST", "/token", "a=1")[0] == 0
    assert ask(port, "POST", "/token")[0] == 429
    time.sleep(0.25)
    assert ask(port, "POST", "/token") == (200, '{"token": "made-up"}')
    assert ask(port, "POST", "/token")[0] == 200
    assert verdict(folder) == 0
    assert json.loads((folder / "log").read_text().splitlines()[1])["body"] == "a=1"


def test_a_client_that_comes_back_too_early_fails(mock: tuple[Path, int], capsys: pytest.CaptureFixture[str]) -> None:
    """It ignores Retry-After."""
    folder, port = mock
    ask(port, "GET", "/text")
    for _ in range(3):
        ask(port, "POST", "/token")
    assert verdict(folder) == 1
    assert "POST /token: request 3 came after 0.0 s and Retry-After was 0.2 s" in capsys.readouterr().out


def test_a_client_that_gives_up_fails(mock: tuple[Path, int], capsys: pytest.CaptureFixture[str]) -> None:
    """An unknown path is reported too."""
    folder, port = mock
    ask(port, "POST", "/token")
    assert ask(port, "GET", "/typo")[0] == 404
    assert verdict(folder) == 1
    out = capsys.readouterr().out
    assert "GET /typo is not in the plan" in out
    assert "POST /token: 1 requests for 3 responses" in out
    assert "GET /text: 0 requests" in out


def test_no_request_at_all_fails(tmp_path: Path) -> None:
    """The server has no log then."""
    (tmp_path / "plan.json").write_text(json.dumps(PLAN))
    assert verdict(tmp_path) == 1


@pytest.mark.parametrize(
    "plan",
    [
        {},
        {"routes": []},
        {"routes": [PLAN["routes"][1], PLAN["routes"][1]]},
        {"routes": [{"method": "GET", "path": "/x"}]},
        {"routes": [{"method": "GET", "path": "/x", "responses": [{"drop": True}]}]},
        {"routes": [{"method": "GET", "path": "/x", "responses": [{}, {"status": 200}]}]},
        {"routes": [{"path": "/x"}]},
    ],
)
def test_a_plan_that_cannot_work_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: object) -> None:
    """A route that only fails would never let the client end."""
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    assert verdict(tmp_path) == 1
    assert "the plan cannot be used" in capsys.readouterr().out
