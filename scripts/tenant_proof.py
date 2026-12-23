"""Decide whether a GET proved the identifiers of another route (APP-TENANT-001).

A refusal means something only when the identifiers are real. A GET proves them
when the member can read the same path, or a path below it.
"""

from __future__ import annotations

import re

_PARAMETER = re.compile(r"{([^}]+)}")


def proof_of(target: str, route: str) -> str:
    """Return the part of a target up to its last identifier, or an empty text.

    Args:
        target: Path and query with the seeds.
        route: The documented route.
    """
    parts = route.partition(" ")[2].split("/")
    last = max((place for place, part in enumerate(parts) if "{" in part), default=-1)
    return "/".join(target.partition("?")[0].split("/")[: last + 1])


def own_proof(target: str, route: str, own: set[str]) -> str:
    """Return the leading part of a target whose identifiers belong to one identity.

    Args:
        target: Path and query with the seeds of the identity.
        route: The documented route.
        own: Names of the parameters that the identity has itself.
    """
    kept = []
    for part in route.partition(" ")[2].split("/"):
        if not set(_PARAMETER.findall(part)) <= own:
            break
        kept.append(part)
    return proof_of(target, f" {'/'.join(kept)}")


def is_proven(proof: str, targets: list[str]) -> bool:
    """Return whether a target that answered the member has the same identifiers.

    Args:
        proof: Result of ``proof_of``. Empty needs no proof.
        targets: Path and query of each GET that answered.
    """
    paths = (f"{target.partition('?')[0]}/" for target in targets)
    return not proof or any(path.startswith(f"{proof}/") for path in paths)
