"""The outsider test calls a real server on this machine."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import check_tenant_outsider as outsider
import pytest

SPEC = {
    "paths": {
        "/health": {"get": {}},
        "/tenants/{tenantId}/notes": {"parameters": [], "get": {}, "post": {}},
        "/tenants/{tenantId}/notes/{noteId}": {"delete": {}},
    }
}
SEEDS = {
    "outsider": {"X-User": "outsider"},
    "member": {"X-User": "member"},
    "params": {"tenantId": "a b", "noteId": 7},
    "routes": {"POST /tenants/{tenantId}/notes": {"body": {"text": "x"}, "query": {"dry": "1"}}},
}


class Api(BaseHTTPRequestHandler):
    """Answers the member with 200 and the outsider with 404, except where a test says so."""

    answers: ClassVar[dict[tuple[str, str], int]] = {}
    seen: ClassVar[list[str]] = []

    def answer(self) -> None:
        """Send the status of this user and method."""
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        user = self.headers["X-User"]
        self.seen.append(f"{user} {self.command} {self.path} {body}".strip())
        status = self.answers.get((user, self.command), 200 if user == "member" else 404)
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = answer

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output short."""


@pytest.fixture
def api(tmp_path: Path) -> Iterator[Path]:
    """Start the API and write its document and seeds."""
    Api.answers, Api.seen = {}, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp_path / "openapi.yaml").write_text(json.dumps(SPEC))
    (tmp_path / "seeds.json").write_text(json.dumps(SEEDS))
    (tmp_path / "url").write_text(f"http://127.0.0.1:{server.server_port}/v1/")
    yield tmp_path
    server.shutdown()
    server.server_close()


def check(api: Path, open_routes: str = "GET /health: liveness, no data", url: str = "") -> int:
    """Run the check against the server."""
    base = url or (api / "url").read_text()
    files = ["--spec", str(api / "openapi.yaml"), "--seeds", str(api / "seeds.json")]
    return outsider.main([*files, "--base-url", base, "--open-routes", open_routes])


def test_an_api_that_checks_the_tenant_passes(api: Path) -> None:
    """The member reads first, and each request has its seeds."""
    assert check(api) == 0
    assert Api.seen == [
        "member GET /v1/tenants/a%20b/notes",
        "outsider GET /v1/tenants/a%20b/notes",
        'outsider POST /v1/tenants/a%20b/notes?dry=1 {"text": "x"}',
        "outsider DELETE /v1/tenants/a%20b/notes/7",
    ]


@pytest.mark.parametrize(
    ("status", "hint"),
    [(200, "answers an outsider with 200"), (302, "with 302"), (401, "signed-in user of another tenant"), (422, "valid body")],
)
def test_any_other_answer_fails(api: Path, capsys: pytest.CaptureFixture[str], status: int, hint: str) -> None:
    """A redirect is not a refusal, and is not followed."""
    Api.answers = {("outsider", "DELETE"): status}
    assert check(api) == 1
    out = capsys.readouterr().out
    assert "DELETE /tenants/{tenantId}/notes/{noteId} answers an outsider" in out
    assert hint in out


def test_a_seed_that_is_not_real_fails(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """404 for everybody proves nothing."""
    Api.answers = {("member", "GET"): 404}
    assert check(api) == 1
    assert "answers the member with 404" in capsys.readouterr().out


def test_a_route_without_a_seed_fails(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The other routes are still called."""
    (api / "seeds.json").write_text(json.dumps({**SEEDS, "params": {"tenantId": "1"}}))
    assert check(api) == 1
    assert "DELETE /tenants/{tenantId}/notes/{noteId} has no seed for noteId" in capsys.readouterr().out
    assert len(Api.seen) == 3


@pytest.mark.parametrize(
    ("open_routes", "message"),
    [
        ("GET /health", "is not 'METHOD /path: reason'"),
        ("GET /gone: old", "GET /gone is not in the document"),
        ("GET /health: ", "is not 'METHOD /path: reason'"),
    ],
)
def test_an_open_route_needs_a_reason(api: Path, capsys: pytest.CaptureFixture[str], open_routes: str, message: str) -> None:
    """A route that left the document leaves the list too."""
    assert check(api, open_routes) == 1
    assert message in capsys.readouterr().out


def test_all_routes_open_is_not_a_pass(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Nothing would be tested (CI-035)."""
    routes = outsider.documented_routes(api / "openapi.yaml")
    assert check(api, "\n".join(f"{route}: reason" for route in routes)) == 1
    assert "every route is open" in capsys.readouterr().out


def test_only_a_local_stack_is_called(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The outsider also calls DELETE."""
    assert check(api, url="https://api.example.com") == 1
    assert "is not on this machine" in capsys.readouterr().out
    assert not Api.seen


@pytest.mark.parametrize(
    ("seeds", "message"),
    [
        ({"member": {"a": "b"}}, "no headers for the outsider"),
        ({"outsider": {"a": "b"}}, "no headers for the member"),
        ({"outsider": {"a": "b"}, "member": {"a": "b"}}, "same headers"),
    ],
)
def test_both_identities_are_needed(api: Path, capsys: pytest.CaptureFixture[str], seeds: object, message: str) -> None:
    """Without the member a wrong URL looks like a pass."""
    (api / "seeds.json").write_text(json.dumps(seeds))
    assert check(api) == 1
    assert message in capsys.readouterr().out


def test_a_document_without_routes_and_a_stopped_stack_fail(api: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Both end with a message and not with a traceback."""
    assert check(api, url="http://127.0.0.1:1") == 1
    (api / "openapi.yaml").write_text("")
    assert check(api) == 1
    assert "documents no route" in capsys.readouterr().out
