"""Tests for HTTP transport and API error handling in check_schedule_liveness."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import check_schedule_liveness as liveness
import pytest


def _http_stdout(status_line: str, body: bytes, sep: bytes = b"\r\n\r\n") -> bytes:
    """Build synthetic ``gh api --include`` stdout bytes.

    Args:
        status_line (str): HTTP status line such as ``HTTP/2.0 200 OK``.
        body (bytes): Response body bytes.
        sep (bytes): Header-body separator (``\\r\\n\\r\\n`` or ``\\n\\n``).

    Returns:
        bytes: Framed HTTP response bytes matching ``gh api --include``.
    """
    return f"{status_line}\nContent-Type: application/json".encode() + sep + body


def _completed(
    returncode: int, stdout: bytes = b"", stderr: bytes = b""
) -> subprocess.CompletedProcess[bytes]:
    """Build a synthetic ``CompletedProcess[bytes]`` for mocked ``gh`` calls.

    Args:
        returncode (int): Process exit status.
        stdout (bytes): Captured stdout bytes.
        stderr (bytes): Captured stderr bytes.

    Returns:
        subprocess.CompletedProcess[bytes]: Completed subprocess instance.
    """
    return subprocess.CompletedProcess(["gh"], returncode, stdout, stderr)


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

    def _fetch(endpoint: str, token: str) -> tuple[int, dict[str, Any]]:
        """Return the matching response for ``endpoint``."""
        assert token
        for suffix, response in routes.items():
            if endpoint.endswith(suffix):
                return response
        raise AssertionError(f"unexpected endpoint requested: {endpoint}")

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


@pytest.mark.parametrize("sep", [b"\r\n\r\n", b"\n\n"])
def test_default_fetch_200_json_object(
    monkeypatch: pytest.MonkeyPatch, sep: bytes
) -> None:
    """HTTP 200 with a JSON object returns ``(200, payload)`` and passes token.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        sep (bytes): Header-body separator to exercise.
    """
    captured: dict[str, Any] = {}
    body = json.dumps({"state": "active"}).encode()

    def _fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        """Record subprocess arguments and return a 200 response."""
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        captured["timeout"] = kwargs["timeout"]
        return _completed(0, _http_stdout("HTTP/2.0 200 OK", body, sep=sep))

    monkeypatch.setattr(subprocess, "run", _fake_run)
    result = liveness.default_fetch("repos/a/b/actions/workflows/s.yml", "tok")
    assert result == (200, {"state": "active"})
    assert captured["cmd"][:5] == ["gh", "api", "--method", "GET", "--include"]
    assert captured["cmd"][-2:] == ["--", "repos/a/b/actions/workflows/s.yml"]
    assert (captured["env"]["GH_TOKEN"], captured["timeout"]) == (
        "tok",
        liveness.REQUEST_TIMEOUT_SECONDS,
    )


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (b"[1, 2]", "non-object"),
        (b"x" * (liveness.MAX_RESPONSE_BYTES + 1), "exceeded"),
        (b"{not-json", "request failed"),
        (b"\xff\xfe", "request failed"),
    ],
)
def test_default_fetch_rejects_invalid_or_oversize_body(
    monkeypatch: pytest.MonkeyPatch, body: bytes, match: str
) -> None:
    """Non-object, invalid, non-UTF8, or oversize JSON bodies raise ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        body (bytes): Synthetic response body bytes.
        match (str): Expected substring in the raised ``ApiError``.
    """
    proc = _completed(0, _http_stdout("HTTP/2.0 200 OK", body))
    monkeypatch.setattr(subprocess, "run", lambda _cmd, **_kw: proc)
    with pytest.raises(liveness.ApiError, match=match):
        liveness.default_fetch("repos/a/b/test", "tok")


def test_default_fetch_http_404_returns_empty_dict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTTP 404 from ``gh api --include`` returns ``(404, {})``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
    """
    proc = _completed(
        1,
        _http_stdout("HTTP/2.0 404 Not Found", b'{"message":"Not Found"}'),
        b"gh: Not Found (HTTP 404)\n",
    )
    monkeypatch.setattr(subprocess, "run", lambda _cmd, **_kw: proc)
    assert liveness.default_fetch("repos/a/b/test", "tok") == (404, {})


@pytest.mark.parametrize(
    ("proc", "match"),
    [
        (
            _completed(
                1,
                _http_stdout("HTTP/2.0 500 Internal Server Error", b"{}"),
                b"gh: Internal Server Error (HTTP 500)\n",
            ),
            "HTTP 500",
        ),
        (
            _completed(0, _http_stdout("HTTP/2.0 204 No Content", b"")),
            "HTTP 204",
        ),
        (
            _completed(1, b"", b"gh: authentication required\n"),
            "authentication required",
        ),
        (
            _completed(1, b"not-an-http-header\n\n{}", b""),
            "without an HTTP status line",
        ),
    ],
)
def test_default_fetch_wraps_http_and_cli_errors(
    monkeypatch: pytest.MonkeyPatch,
    proc: subprocess.CompletedProcess[bytes],
    match: str,
) -> None:
    """Non-404 HTTP errors and missing status lines raise ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        proc (subprocess.CompletedProcess[bytes]): Synthetic subprocess result.
        match (str): Expected substring in the raised ``ApiError``.
    """
    monkeypatch.setattr(subprocess, "run", lambda _cmd, **_kw: proc)
    with pytest.raises(liveness.ApiError, match=match):
        liveness.default_fetch("repos/a/b/test", "tok")


@pytest.mark.parametrize(
    "exc",
    [
        FileNotFoundError("gh not found"),
        subprocess.TimeoutExpired(["gh"], 30),
    ],
)
def test_default_fetch_wraps_subprocess_exceptions(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    """Missing ``gh`` binary and subprocess timeouts raise ``ApiError``.

    Args:
        monkeypatch (pytest.MonkeyPatch): Active pytest monkeypatch fixture.
        exc (Exception): Synthetic subprocess exception to raise.
    """

    def _raise_err(_cmd: list[str], **_kw: Any) -> object:
        """Raise the parametrized subprocess error."""
        raise exc

    monkeypatch.setattr(subprocess, "run", _raise_err)
    with pytest.raises(liveness.ApiError, match="request failed"):
        liveness.default_fetch("repos/a/b/test", "tok")
