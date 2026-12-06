"""Tests for HTTP transport and API error handling in check_schedule_liveness."""

from __future__ import annotations

import email.message
import io
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

import check_schedule_liveness as liveness
import pytest


@dataclass
class _FakeResp:
    """Minimal context-manager stand-in for ``urllib.request.urlopen``.

    Attributes:
        status (int): HTTP status code.
        body (bytes): Raw response body bytes.
    """

    status: int
    body: bytes

    def read(self, _limit: int = -1) -> bytes:
        """Return stored payload bytes.

        Args:
            _limit (int): Optional read byte limit (ignored).

        Returns:
            bytes: Stored payload bytes.
        """
        return self.body

    def __enter__(self) -> Self:
        """Enter context manager returning ``self``.

        Returns:
            Self: This fake response instance.
        """
        return self

    def __exit__(self, *_args: object) -> None:
        """Exit context manager without suppressing exceptions."""


def _setup_scheduled_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Create one scheduled workflow and set ``GH_TOKEN``.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "s.yml").write_text(
        "on:\n  schedule:\n    - cron: '0 4 * * *'\n", encoding="utf-8"
    )
    monkeypatch.setenv("GH_TOKEN", "tok")


def _route_fetcher(routes: dict[str, tuple[int, dict[str, Any]]]) -> liveness.Fetcher:
    """Build a suffix-matching in-memory fetcher for API tests.

    Args:
        routes (dict[str, tuple[int, dict[str, Any]]]): Suffix-to-response map.

    Returns:
        liveness.Fetcher: Callable matching the ``Fetcher`` protocol.
    """

    def _fetch(url: str, token: str) -> tuple[int, dict[str, Any]]:
        """Return the matching response for ``url``."""
        assert token
        for suffix, response in routes.items():
            if url.endswith(suffix):
                return response
        raise AssertionError(f"unexpected URL requested: {url}")

    return _fetch


@pytest.mark.parametrize(
    ("routes", "expected_err"),
    [
        ({"/workflows/s.yml": (500, {})}, "HTTP 500"),
        (
            {
                "/workflows/s.yml": (200, {"state": "active"}),
                "/workflows/s.yml/runs?event=schedule&per_page=1": (403, {}),
            },
            "HTTP 403",
        ),
    ],
)
def test_main_api_http_errors_exit_two(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    routes: dict[str, tuple[int, dict[str, Any]]],
    expected_err: str,
) -> None:
    """Unexpected HTTP status from workflow or runs endpoint exits 2.

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        capsys (pytest.CaptureFixture[str]): Captured stdout/stderr fixture.
        routes (dict[str, tuple[int, dict[str, Any]]]): Canned API responses.
        expected_err (str): Expected substring in stderr output.
    """
    _setup_scheduled_repo(tmp_path, monkeypatch)
    rc = liveness.main(
        [str(tmp_path), "--repo", "pirlruc/example"],
        fetcher=_route_fetcher(routes),
    )
    assert rc == 2
    assert expected_err in capsys.readouterr().err


@pytest.mark.parametrize(
    "runs_response",
    [
        (404, {}),
        (200, {"workflow_runs": []}),
        (200, {"workflow_runs": [{}]}),
    ],
)
def test_main_runs_404_or_empty_yields_strict_finding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    runs_response: tuple[int, dict[str, Any]],
) -> None:
    """Runs 404 or empty/malformed workflow_runs yields a finding (strict exit 1).

    Args:
        tmp_path (Path): Pytest temporary directory.
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        runs_response (tuple[int, dict[str, Any]]): Canned runs endpoint response.
    """
    _setup_scheduled_repo(tmp_path, monkeypatch)
    fetcher = _route_fetcher(
        {
            "/workflows/s.yml": (200, {"state": "active"}),
            "/workflows/s.yml/runs?event=schedule&per_page=1": runs_response,
        }
    )
    assert (
        liveness.main(
            [str(tmp_path), "--repo", "pirlruc/example", "--strict"],
            fetcher=fetcher,
        )
        == 1
    )


def test_default_fetch_rejects_non_https() -> None:
    """Non-HTTPS URLs are refused before sending bearer tokens."""
    with pytest.raises(liveness.ApiError, match="non-HTTPS"):
        liveness.default_fetch("http://api.github.com/repos/a/b", "tok")


def test_default_fetch_200_json_object(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP 200 with a JSON object returns ``(200, payload)``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    body = json.dumps({"state": "active"}).encode()
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda _req, timeout=30: _FakeResp(200, body)
    )
    assert liveness.default_fetch("https://api.github.com/test", "tok") == (
        200,
        {"state": "active"},
    )


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (b"[1, 2]", "non-object"),
        (b"x" * (liveness.MAX_RESPONSE_BYTES + 1), "exceeded"),
    ],
)
def test_default_fetch_rejects_invalid_or_oversize_body(
    monkeypatch: pytest.MonkeyPatch, body: bytes, match: str
) -> None:
    """Non-object or oversize JSON bodies raise ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        body (bytes): Synthetic response body bytes.
        match (str): Expected substring in the raised ``ApiError``.
    """
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda _req, timeout=30: _FakeResp(200, body)
    )
    with pytest.raises(liveness.ApiError, match=match):
        liveness.default_fetch("https://api.github.com/test", "tok")


def test_default_fetch_http_404_returns_empty_dict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTTP 404 is returned as ``(404, {})`` instead of raising ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """

    def _raise_404(_req: object, timeout: int = 30) -> object:
        """Raise a synthetic HTTP 404 error."""
        raise urllib.error.HTTPError(
            "https://api.github.com/test",
            404,
            "Not Found",
            email.message.Message(),
            io.BytesIO(b""),
        )

    monkeypatch.setattr(urllib.request, "urlopen", _raise_404)
    assert liveness.default_fetch("https://api.github.com/test", "tok") == (404, {})


@pytest.mark.parametrize(
    ("exc", "match"),
    [
        (
            urllib.error.HTTPError(
                "https://api.github.com/test",
                500,
                "Server Error",
                email.message.Message(),
                io.BytesIO(b""),
            ),
            "HTTP 500",
        ),
        (urllib.error.URLError("connection refused"), "request failed"),
    ],
)
def test_default_fetch_wraps_http_and_transport_errors(
    monkeypatch: pytest.MonkeyPatch, exc: Exception, match: str
) -> None:
    """Non-404 HTTP errors and transport errors raise ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        exc (Exception): Synthetic urllib error to raise.
        match (str): Expected substring in the raised ``ApiError``.
    """

    def _raise_err(_req: object, timeout: int = 30) -> object:
        """Raise the parametrized transport error."""
        raise exc

    monkeypatch.setattr(urllib.request, "urlopen", _raise_err)
    with pytest.raises(liveness.ApiError, match=match):
        liveness.default_fetch("https://api.github.com/test", "tok")
