#!/usr/bin/env python3
"""A local HTTP server that fails on purpose (APP-PIPE-001).

The plan is JSON. Each route answers with its responses in order, and repeats the
last one:

    {"routes": [{"method": "POST", "path": "/token", "responses": [
        {"drop": true},
        {"status": 429, "headers": {"Retry-After": "2"}},
        {"status": 200, "json": {"token": "made-up"}}]}]}

``serve`` writes one JSON line per request. ``verify`` reads them and fails when
the client did not reach the last response of a route, came back before
``Retry-After``, or called a path that is not in the plan.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

# A client may round the wait down to whole seconds and clocks differ a little.
TOLERANCE = 0.05
clock = time.monotonic


def _usable(responses: list[dict[str, Any]]) -> bool:
    """Return whether a client that keeps trying gets an answer in the end."""
    complete = all(item.get("drop") or item.get("status") for item in responses)
    return bool(responses) and complete and not responses[-1].get("drop")


def read_plan(path: Path) -> dict[str, list[dict[str, Any]]]:
    """Return the responses by ``METHOD /path``.

    Raises:
        ValueError: The plan has no route, or a route has no usable response.
    """
    plan: dict[str, list[dict[str, Any]]] = {}
    for route in json.loads(path.read_text(encoding="utf-8")).get("routes", []):
        name = f"{route['method'].upper()} {route['path']}"
        if name in plan:
            raise ValueError(f"{name} is in the plan twice")
        plan[name] = route.get("responses", [])
    if not plan:
        raise ValueError("the plan has no route")
    unusable = [name for name, responses in plan.items() if not _usable(responses)]
    if unusable:
        raise ValueError(f"{unusable[0]} needs a status or drop in each response, and a status in the last one")
    return plan


class Server(ThreadingHTTPServer):
    """The server with its plan and its log."""

    daemon_threads = True

    def __init__(self, port: int, plan: dict[str, list[dict[str, Any]]], log: Path) -> None:
        """Listen on the loopback address only."""
        super().__init__(("127.0.0.1", port), Handler)
        self.plan, self.log = plan, log
        self.calls: dict[str, int] = {}
        self.lock = threading.Lock()

    def next_response(self, name: str, body: bytes) -> dict[str, Any]:
        """Write the request to the log and return the planned response."""
        with self.lock:
            index = self.calls.get(name, 0)
            self.calls[name] = index + 1
            entry = {"at": clock(), "route": name, "call": index + 1, "body": body.decode(errors="replace")}
            with self.log.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry) + "\n")
        responses = self.plan.get(name, [{"status": 404}])
        return responses[min(index, len(responses) - 1)]


class Handler(BaseHTTPRequestHandler):
    """Answers every method from the plan."""

    server: Server
    protocol_version = "HTTP/1.1"

    def answer(self) -> None:
        """Read the request and send the planned response, or close the connection."""
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        planned = self.server.next_response(f"{self.command} {self.path.partition('?')[0]}", body)
        self.close_connection = True
        if planned.get("drop"):
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        content = json.dumps(planned["json"]).encode() if "json" in planned else str(planned.get("text", "")).encode()
        self.send_response(planned["status"])
        kind = "application/json" if "json" in planned else "text/plain"
        for key, value in {"Content-Type": kind, **(planned.get("headers") or {}), "Content-Length": len(content)}.items():
            self.send_header(key, str(value))
        self.end_headers()
        self.wfile.write(content)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = answer


def _wait_of(response: dict[str, Any]) -> float:
    """Return the seconds of a Retry-After header, or 0."""
    headers = {key.lower(): value for key, value in (response.get("headers") or {}).items()}
    return float(headers.get("retry-after", 0))


def route_problems(name: str, responses: list[dict[str, Any]], times: list[float]) -> list[str]:
    """Judge the requests to one route.

    Args:
        name: ``METHOD /path``.
        responses: Planned responses.
        times: Time of each request.
    """
    if len(times) < len(responses):
        return [f"{name}: {len(times)} requests for {len(responses)} responses, so the client stopped before the last one"]
    waits = [(_wait_of(response), later - earlier) for response, earlier, later in zip(responses, times, times[1:], strict=False)]
    return [
        f"{name}: request {number} came after {gap:.1f} s and Retry-After was {wait:g} s"
        for number, (wait, gap) in enumerate(waits, 2)
        if gap < wait - TOLERANCE
    ]


def verify(plan: dict[str, list[dict[str, Any]]], log: Path) -> list[str]:
    """Return what the client did wrong.

    Args:
        plan: Responses by route.
        log: Log of ``serve``.
    """
    times: dict[str, list[float]] = {}
    for line in log.read_text(encoding="utf-8").splitlines() if log.is_file() else []:
        entry = json.loads(line)
        times.setdefault(entry["route"], []).append(entry["at"])
    problems = [f"{name} is not in the plan" for name in sorted(set(times) - set(plan))]
    for name, responses in plan.items():
        problems += route_problems(name, responses, times.get(name, []))
    return problems


def serve(plan: dict[str, list[dict[str, Any]]], options: argparse.Namespace) -> int:
    """Listen until the process is stopped. The URL file appears when the port is open."""
    with Server(options.port, plan, options.log) as server:
        options.url_file.write_text(f"http://127.0.0.1:{server.server_port}\n", encoding="utf-8")
        server.serve_forever()
    return 0


def main(argv: list[str]) -> int:
    """Run the server or judge its log."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["serve", "verify"])
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--url-file", type=Path)
    options = parser.parse_args(argv)
    try:
        plan = read_plan(options.plan)
    except (OSError, ValueError, KeyError) as error:
        print(f"::error::the plan cannot be used: {error}")
        return 1
    if options.mode == "serve":
        return serve(plan, options)
    problems = verify(plan, options.log)
    print(*(f"::error::{problem}" for problem in problems), f"{len(plan)} routes, {len(problems)} problems", sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
