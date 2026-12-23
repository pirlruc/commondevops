"""A small API on this machine, for the tests of check_tenant_outsider."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import check_tenant_outsider as outsider

SPEC = {
    "paths": {
        "/health": {"get": {}},
        "/tenants/{tenantId}/notes": {"parameters": [], "get": {}, "post": {}},
        "/tenants/{tenantId}/notes/{noteId}": {"get": {}, "delete": {}},
    }
}
SEEDS = {
    "outsider": {"X-User": "outsider"},
    "member": {"X-User": "member"},
    "params": {"tenantId": "a b", "noteId": 7},
    "routes": {"POST /tenants/{tenantId}/notes": {"body": {"text": "x"}, "query": {"dry": "1"}}},
}


DELETE = "DELETE /tenants/{tenantId}/notes/{noteId}"
ANNA = {"headers": {"X-User": "anna"}}
BERTA = {"headers": {"X-User": "berta"}}
CARL = {"headers": {"X-User": "carl"}, "params": {"tenantId": "2"}}
DORA = {"headers": {"X-User": "dora"}, "denied": [DELETE]}


class Api(BaseHTTPRequestHandler):
    """Answers the member with 200 and the outsider with 404, except where a test says so."""

    answers: ClassVar[dict[tuple[str, str], int]] = {}
    seen: ClassVar[list[str]] = []

    @staticmethod
    def decide(user: str, method: str, path: str) -> int:
        """Return the status when a test names none for this user and method."""
        return 200 if user == "member" else 404

    def answer(self) -> None:
        """Send the status of this user and method."""
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        user = self.headers["X-User"]
        self.seen.append(f"{user} {self.command} {self.path} {body}".strip())
        status = self.answers.get((user, self.command), self.decide(user, self.command, self.path))
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = answer

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output short."""


@contextmanager
def running_api(tmp_path: Path) -> Iterator[Path]:
    """Start the API and write its document and seeds."""
    Api.answers, Api.seen = {}, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    (tmp_path / "openapi.yaml").write_text(json.dumps(SPEC))
    (tmp_path / "seeds.json").write_text(json.dumps(SEEDS))
    (tmp_path / "url").write_text(f"http://127.0.0.1:{server.server_port}/v1/")
    try:
        yield tmp_path
    finally:
        server.shutdown()
        server.server_close()


def seed(api: Path, **changes: Any) -> None:
    """Write a seed file of version 2, in which anna owns the data."""
    people = {"anna": ANNA, "berta": BERTA, "carl": CARL, "dora": DORA}
    data = {"version": 2, "owner": "anna", "identities": people, "params": {"tenantId": "1", "noteId": "7"}, **changes}
    (api / "seeds.json").write_text(json.dumps(data))


def check(api: Path, open_routes: str = "GET /health: liveness, no data", url: str = "", unproven: str = "") -> int:
    """Run the check against the server."""
    base = url or (api / "url").read_text()
    files = ["--spec", str(api / "openapi.yaml"), "--seeds", str(api / "seeds.json")]
    return outsider.main([*files, "--base-url", base, "--open-routes", open_routes, "--unproven-routes", unproven])
