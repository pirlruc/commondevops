#!/usr/bin/env python3
"""Call every documented route of a test stack as an outsider (APP-TENANT-001).

The routes come from the OpenAPI document, so a new route cannot be missed.
``tenant_seeds`` describes the seed file. The member, or the owner of version 2, owns
the seeded data. A GET that does not answer the member proves nothing about the
outsider, so it fails too. The member calls no other method, so a GET below the same
identifiers has to prove them for a POST, PUT, or DELETE.
The stack has to be on this machine, because the outsider also calls DELETE.
"""

from __future__ import annotations

import argparse
import http.client
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from tenant_proof import is_proven, own_proof, proof_of
from tenant_seeds import Identity, Seeds, read_seeds

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
LOCAL = ("127.0.0.1", "localhost", "::1")
DENIED = (403, 404)
TIMEOUT = 30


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


def ask(base: str, route: str, seeds: Seeds, who: Identity) -> int:
    """Send one request without following a redirect and return the status."""
    parts = urlsplit(base)
    maker = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    connection = maker(parts.hostname or "", parts.port, timeout=TIMEOUT)
    body = seeds.routes.get(route, {}).get("body")
    extra = {} if body is None else {"Content-Type": "application/json"}
    payload = None if body is None else json.dumps(body)
    try:
        connection.request(
            route.partition(" ")[0], parts.path.rstrip("/") + seeds.target(route, who), payload, {**extra, **who.headers}
        )
        return connection.getresponse().status
    finally:
        connection.close()


def judge_member(route: str, status: int) -> str:
    """Return why the answer to the member makes the test useless, or an empty text."""
    if is_answer(status):
        return ""
    return f"{route} answers the member with {status}, so its seed is not real and the outsider proves nothing"


def is_answer(status: int) -> bool:
    """Return whether the status is a success."""
    return 200 <= status < 300


def judge_outsider(route: str, status: int, who: str) -> str:
    """Return what is wrong with the answer to another identity, or an empty text."""
    if status in DENIED:
        return ""
    hint = {401: ". It has to be a signed-in user of another tenant or role", 422: ". Give the route a valid body in the seed file"}
    return f"{route} answers {who} with {status}, not 403 or 404{hint.get(status, '')}"


def seeded_routes(routes: list[str], seeds: Seeds) -> tuple[list[str], list[str]]:
    """Return the routes that have every seed, and one line for each other route."""
    ready, problems = [], []
    for route in routes:
        try:
            seeds.target(route)
            ready.append(route)
        except ValueError as error:
            problems.append(str(error))
    return ready, problems


def answers_to(who: Identity, base: str, routes: list[str], seeds: Seeds) -> dict[str, int]:
    """Call each GET as one identity and return the status by route."""
    return {route: ask(base, route, seeds, who) for route in routes if route.startswith("GET ")}


def targets_of(who: Identity, answers: dict[str, int], seeds: Seeds) -> list[str]:
    """Return the path and query of each GET that answered an identity."""
    return [seeds.target(route, who) for route, status in answers.items() if is_answer(status)]


def judge_proof(route: str, proof: str, proven: list[str], who: str) -> str:
    """Return why a refusal on a route could be a made-up identifier, or an empty text.

    Args:
        route: The documented route.
        proof: Part of its target that has to be real. Empty needs no proof.
        proven: Targets that answered ``who``.
        who: Name of the identity that the identifiers belong to.
    """
    if is_proven(proof, proven):
        return ""
    return f"{route} has no GET that proves {proof} to {who}, so a 404 can be a made-up identifier. Fix the seed, or name the route in unproven_routes"


def judged_routes(who: Identity, ready: list[str]) -> list[str]:
    """Return the routes that have to refuse an identity.

    Args:
        who: An identity other than the owner.
        ready: Routes that belong to a tenant and have every seed.

    Raises:
        ValueError: A denied route is not one of them, or no route is left.
    """
    if who.denied is not None:
        if unknown := [route for route in who.denied if route not in ready]:
            raise ValueError(f"{who.name} is denied {', '.join(unknown)}, which is open, has no seed, or is not in the document")
        return who.denied
    judged = [route for route in ready if not who.owns(route)]
    if not judged:
        raise ValueError(f"{who.name} owns every route, so it tests nothing")
    return judged


def judge_identity(who: Identity, base: str, ready: list[str], seeds: Seeds, unproven: set[str]) -> list[str]:
    """Call the routes of one identity that is not the owner.

    Its own GETs come first: they show that its own identifiers are real, and that a
    limited role can sign in at all. Otherwise a refusal says nothing about the route.

    Args:
        who: The identity.
        base: Base URL on this machine.
        ready: Routes that belong to a tenant and have every seed.
        seeds: Identities and identifiers.
        unproven: Routes whose identifiers no GET has to prove.
    """
    judged = judged_routes(who, ready)
    allowed = [route for route in ready if route not in judged]
    own = targets_of(who, answers_to(who, base, allowed, seeds), seeds)
    problems = []
    if who.denied is not None and not own:
        problems.append(f"no GET answers {who.name}, so its refusals do not come from its role")
    problems += [
        judge_proof(route, own_proof(seeds.target(route, who), route, set(who.params)), own, who.name)
        for route in judged
        if route not in unproven
    ]
    return problems + [judge_outsider(route, ask(base, route, seeds, who), who.name) for route in judged]


def judge_owner(base: str, ready: list[str], seeds: Seeds, public: set[str], unproven: set[str]) -> list[str]:
    """Return one line for each identifier that the owner cannot prove.

    Args:
        base: Base URL on this machine.
        ready: Routes that belong to a tenant and have every seed.
        seeds: Identities and identifiers.
        public: Open routes. A GET there can prove an identifier, and is not judged.
        unproven: Routes whose identifiers no GET has to prove.
    """
    answers = answers_to(seeds.owner, base, ready, seeds)
    problems = [judge_member(route, status) for route, status in answers.items()]
    helpers, _ = seeded_routes(sorted(route for route in public if "{" in route), seeds)
    answers |= answers_to(seeds.owner, base, helpers, seeds)
    proven = targets_of(seeds.owner, answers, seeds)
    writes = [route for route in ready if route not in answers and route not in unproven]
    return problems + [judge_proof(route, proof_of(seeds.target(route), route), proven, "the member") for route in writes]


def find_problems(base: str, routes: list[str], seeds: Seeds, public: set[str], unproven: set[str]) -> list[str]:
    """Call the routes as the owner and then as each other identity.

    The owner reads first. An outsider that can delete would change the result.

    Args:
        base: Base URL on this machine.
        routes: Routes that belong to a tenant.
        seeds: Identities and identifiers.
        public: Open routes.
        unproven: Routes whose identifiers no GET has to prove.
    """
    ready, problems = seeded_routes(routes, seeds)
    problems += judge_owner(base, ready, seeds, public, unproven)
    for who in seeds.others:
        problems += judge_identity(who, base, ready, seeds, unproven)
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
    seeds = read_seeds(options.seeds)
    print(f"{len(tested)} routes as {', '.join(who.name for who in seeds.others)}, {len(open_routes)} open by request, {len(unproven)} without a proof by request")
    return find_problems(options.base_url, tested, seeds, open_routes, unproven)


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
