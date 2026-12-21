"""The mock fails on purpose, and tells a client that retries from one that does not."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from mock_client import PLAN, ask, start, verdict


@pytest.fixture(name="mock")
def fixture_mock(tmp_path: Path) -> tuple[Path, int]:
    """Start the server."""
    return start(tmp_path)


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
