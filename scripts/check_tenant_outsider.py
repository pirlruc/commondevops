#!/usr/bin/env python3
"""Call every documented route of a test stack as an outsider (APP-TENANT-001).

The routes come from the OpenAPI document, so a new route cannot be missed. The
seed file is JSON:

    {"outsider": {"Authorization": "Bearer ..."}, "member": {"Authorization": "Bearer ..."},
     "params": {"tenantId": "1"},
     "routes": {"POST /tenants/{tenantId}/notes": {"body": {"text": "x"}, "query": {}, "params": {}}}}

The member owns the seeded data. A GET that does not answer the member proves
nothing about the outsider, so it fails too. The member calls no other method, so
a GET below the same identifiers has to prove them for a POST, PUT, or DELETE.
The stack has to be on this machine, because the outsider also calls DELETE.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

import yaml
from tenant_proof import is_proven, proof_of

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
LOCAL = ("127.0.0.1", "localhost", "::1")
DENIED = (403, 404)
TIMEOUT = 30


@dataclass
class Seeds:
    """Identities and identifiers that the caller supplies."""

    outsider: dict[str, str]
    member: dict[str, str]
    params: dict[str, str] = field(default_factory=dict)
    routes: dict[str, dict[str, Any]] = field(default_factory=dict)


def read_seeds(path: Path) -> Seeds:
    """Read the seed file.

    Raises:
        ValueError: The outsider or the member has no header.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    for who in ("outsider", "member"):
        if not data.get(who):
            raise ValueError(f"{path} has no headers for the {who}")
    if data["outsider"] == data["member"]:
        raise ValueError(f"{path} has the same headers for the outsider and the member")
    return Seeds(data["outsider"], data["member"], data.get("params") or {}, data.get("routes") or {})


def documented_routes(spec: Path) -> list[str]:
    """Return ``METHOD /path`` for each operation of the document.

    Raises:
        ValueError: The document has no operation, or a path is in another place.
    """
    document = yaml.safe_load(spec.read_text(encoding="utf-8")) or {}
    paths: dict[str, Any] = document.get("paths") or {}
    reject_references(paths)
    routes = [f"{method.upper()} {path}" for path, item in paths.items() for method in METHODS if method in item]
    if not routes:
        raise ValueError(f"{spec} documents no route")
    return routes


def reject_references(paths: dict[str, Any]) -> None:
    """Raise when a path item is in another place, because its routes are not known.

    Raises:
        ValueError: The names of these paths.
    """
    if elsewhere := [path for path, item in paths.items() if "$ref" in item]:
        raise ValueError(f"{', '.join(elsewhere)} is a $ref, so its routes are not known. Bundle the document first")


def read_exceptions(text: str, routes: list[str]) -> set[str]:
    """Return the routes that the caller names with a reason.

    Args:
        text: One ``METHOD /path: reason`` per line.
        routes: Documented routes.

    Raises:
        ValueError: A line has no reason, or names a route that is not documented.
    """
    names = set()
    for line in filter(None, map(str.strip, text.splitlines())):
        name, found, reason = line.partition(": ")
        if not found or not reason.strip():
            raise ValueError(f"'{line}' is not 'METHOD /path: reason'")
        if name not in routes:
            raise ValueError(f"{name} is not in the document")
        names.add(name)
    return names


def target_of(route: str, seeds: Seeds) -> str:
    """Return the path and query of a route with its seeds.

    Raises:
        ValueError: A path parameter has no seed.
    """
    given = seeds.routes.get(route, {})
    params = {**seeds.params, **(given.get("params") or {})}
    path = route.partition(" ")[2]
    missing = [name for name in re.findall(r"{([^}]+)}", path) if not str(params.get(name) or "")]
    if missing:
        raise ValueError(f"{route} has no seed for {', '.join(missing)}")
    filled = re.sub(r"{([^}]+)}", lambda found: quote(str(params[found.group(1)]), safe=""), path)
    query = urlencode(given.get("query") or {}, doseq=True)
    return f"{filled}?{query}" if query else filled


def ask(base: str, route: str, seeds: Seeds, headers: dict[str, str]) -> int:
    """Send one request without following a redirect and return the status."""
    parts = urlsplit(base)
    maker = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    connection = maker(parts.hostname or "", parts.port, timeout=TIMEOUT)
    body = seeds.routes.get(route, {}).get("body")
    extra = {} if body is None else {"Content-Type": "application/json"}
    payload = None if body is None else json.dumps(body)
    try:
        connection.request(route.partition(" ")[0], parts.path.rstrip("/") + target_of(route, seeds), payload, {**extra, **headers})
        return connection.getresponse().status
    finally:
        connection.close()


def judge_member(route: str, status: int) -> str:
    """Return why the answer to the member makes the test useless, or an empty text."""
    if 200 <= status < 300:
        return ""
    return f"{route} answers the member with {status}, so its seed is not real and the outsider proves nothing"


def judge_outsider(route: str, status: int) -> str:
    """Return what is wrong with the answer to the outsider, or an empty text."""
    if status in DENIED:
        return ""
    hint = {401: ". The outsider has to be a signed-in user of another tenant", 422: ". Give the route a valid body in the seed file"}
    return f"{route} answers an outsider with {status}, not 403 or 404{hint.get(status, '')}"


def seeded_routes(routes: list[str], seeds: Seeds) -> tuple[list[str], list[str]]:
    """Return the routes that have every seed, and one line for each other route."""
    ready, problems = [], []
    for route in routes:
        try:
            target_of(route, seeds)
            ready.append(route)
        except ValueError as error:
            problems.append(str(error))
    return ready, problems


def member_answers(base: str, routes: list[str], seeds: Seeds) -> dict[str, int]:
    """Call each GET as the member and return the status by route."""
    return {route: ask(base, route, seeds, seeds.member) for route in routes if route.startswith("GET ")}


def judge_proof(route: str, seeds: Seeds, proven: list[str]) -> str:
    """Return why a refusal on a route could be a made-up identifier, or an empty text.

    Args:
        route: A route other than a GET.
        seeds: Identities and identifiers.
        proven: Targets that answered the member.
    """
    proof = proof_of(target_of(route, seeds), route)
    if is_proven(proof, proven):
        return ""
    return f"{route} has no GET that proves {proof} to the member, so a 404 can be a made-up identifier. Fix the seed, or name the route in unproven_routes"


def unproven_writes(routes: list[str], seeds: Seeds, answers: dict[str, int]) -> list[str]:
    """Return one line for each route whose identifiers no GET proved.

    Args:
        routes: Routes to prove.
        seeds: Identities and identifiers.
        answers: Status of each GET that the member called.
    """
    proven = [target_of(route, seeds) for route, status in answers.items() if not judge_member(route, status)]
    return [judge_proof(route, seeds, proven) for route in routes if route not in answers]


def find_problems(base: str, routes: list[str], seeds: Seeds, public: set[str], unproven: set[str]) -> list[str]:
    """Call the routes as the member and then as the outsider.

    The member reads first. An outsider that can delete would change the result.

    Args:
        base: Base URL on this machine.
        routes: Routes that belong to a tenant.
        seeds: Identities and identifiers.
        public: Open routes. A GET there can prove an identifier, and is not judged.
        unproven: Routes whose identifiers no GET has to prove.
    """
    ready, problems = seeded_routes(routes, seeds)
    answers = member_answers(base, ready, seeds)
    problems += [judge_member(route, status) for route, status in answers.items()]
    helpers, _ = seeded_routes(sorted(route for route in public if "{" in route), seeds)
    answers |= member_answers(base, helpers, seeds)
    problems += unproven_writes(sorted(set(ready) - unproven, key=ready.index), seeds, answers)
    problems += [judge_outsider(route, ask(base, route, seeds, seeds.outsider)) for route in ready]
    return [problem for problem in problems if problem]


def check(options: argparse.Namespace) -> list[str]:
    """Read the inputs and call the stack.

    Raises:
        ValueError: The URL is not local, or no route is left to test.
    """
    if urlsplit(options.base_url).hostname not in LOCAL:
        raise ValueError(f"{options.base_url} is not on this machine")
    routes = documented_routes(options.spec)
    open_routes = read_exceptions(options.open_routes, routes)
    unproven = read_exceptions(options.unproven_routes, routes)
    tested = [route for route in routes if route not in open_routes]
    if not tested:
        raise ValueError("every route is open, so nothing was tested")
    print(f"{len(tested)} routes as an outsider, {len(open_routes)} open by request, {len(unproven)} without a proof by request")
    return find_problems(options.base_url, tested, read_seeds(options.seeds), open_routes, unproven)


def main(argv: list[str]) -> int:
    """Report each route that answers an outsider."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--seeds", type=Path, required=True)
    parser.add_argument("--open-routes", default="", help="One 'METHOD /path: reason' per line")
    parser.add_argument("--unproven-routes", default="", help="Routes without a GET that proves their identifiers, in the same form")
    try:
        problems = check(parser.parse_args(argv))
    except (OSError, ValueError, yaml.YAMLError, http.client.HTTPException) as error:
        problems = [str(error) or type(error).__name__]
    print(*(f"::error::{problem}" for problem in problems), sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
