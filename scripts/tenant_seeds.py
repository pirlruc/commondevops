"""Read the identities and identifiers of the outsider test (APP-TENANT-002).

Version 1 has no ``version`` key: one ``outsider`` and one ``member``, each with its
request headers. Version 2 names any number of identities:

    {"version": 2, "owner": "anna",
     "identities": {
       "anna": {"headers": {"Authorization": "Bearer ..."}},
       "berta": {"headers": {"Authorization": "Bearer ..."}},
       "carl": {"headers": {"Authorization": "Bearer ..."}, "params": {"tenantId": "2"}},
       "dora": {"headers": {"Authorization": "Bearer ..."}, "denied": ["DELETE /tenants/{tenantId}"]}},
     "params": {"tenantId": "1", "noteId": "7"}, "routes": {}}

``params`` at the top are the identifiers of the owner. ``params`` of an identity
replace them, so carl sends the note of anna below his own tenant. ``denied`` limits
an identity to the routes that its role must not call.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

_PARAMETER = re.compile(r"{([^}]+)}")
_FILE_KEYS = {"version", "owner", "identities", "params", "routes"}
_IDENTITY_KEYS = {"headers", "params", "denied"}


@dataclass(frozen=True)
class Identity:
    """One user of the stack."""

    name: str
    headers: dict[str, str]
    params: dict[str, str] = field(default_factory=dict)
    denied: list[str] | None = None

    def owns(self, route: str) -> bool:
        """Return whether every identifier of a route belongs to this identity."""
        names = _PARAMETER.findall(route)
        return bool(names) and set(names) <= set(self.params)


def _fill(route: str, params: dict[str, str]) -> str:
    """Return the path of a route with an identifier for each parameter.

    Raises:
        ValueError: A path parameter has no seed.
    """
    path = route.partition(" ")[2]
    missing = [name for name in _PARAMETER.findall(path) if not str(params.get(name) or "")]
    if missing:
        raise ValueError(f"{route} has no seed for {', '.join(missing)}")
    return _PARAMETER.sub(lambda found: quote(str(params[found.group(1)]), safe=""), path)


@dataclass(frozen=True)
class Seeds:
    """Identities and identifiers that the caller supplies."""

    owner: Identity
    others: list[Identity]
    params: dict[str, str] = field(default_factory=dict)
    routes: dict[str, dict[str, Any]] = field(default_factory=dict)

    def target(self, route: str, who: Identity | None = None) -> str:
        """Return the path and query of a route for one identity, or for the owner.

        Raises:
            ValueError: A path parameter has no seed.
        """
        given = self.routes.get(route, {})
        params = {**self.params, **(given.get("params") or {}), **(who or self.owner).params}
        filled = _fill(route, params)
        query = urlencode(given.get("query") or {}, doseq=True)
        return f"{filled}?{query}" if query else filled


def _reject_unknown(where: str, given: dict[str, Any], known: set[str]) -> None:
    """Raise for a key that would be ignored, such as a typing error.

    Raises:
        ValueError: The names of these keys.
    """
    if unknown := sorted(set(given) - known):
        raise ValueError(f"{where} has the unknown key {', '.join(unknown)}")


def _identity(name: str, given: dict[str, Any]) -> Identity:
    """Return one identity of version 2.

    Raises:
        ValueError: A key is not known, or the list of denied routes is empty.
    """
    _reject_unknown(f"the identity {name}", given, _IDENTITY_KEYS)
    if given.get("denied") == []:
        raise ValueError(f"the identity {name} has an empty list of denied routes, so it tests nothing")
    return Identity(name, given.get("headers") or {}, given.get("params") or {}, given.get("denied"))


def _version_2(data: dict[str, Any]) -> tuple[Identity, list[Identity]]:
    """Return the owner and the other identities.

    Raises:
        ValueError: The owner is not one of the identities.
    """
    _reject_unknown("the seed file", data, _FILE_KEYS)
    people = {name: _identity(name, given) for name, given in (data.get("identities") or {}).items()}
    owner = people.pop(data.get("owner") or "", None)
    if owner is None:
        raise ValueError("the owner of the seed file is not one of its identities")
    return owner, list(people.values())


def _version_1(data: dict[str, Any]) -> tuple[Identity, list[Identity]]:
    """Return the member and the outsider."""
    return Identity("the member", data.get("member") or {}), [Identity("an outsider", data.get("outsider") or {})]


def read_seeds(path: Path) -> Seeds:
    """Read the seed file.

    Raises:
        ValueError: The version is not known, or two identities are not different users.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    readers = {1: _version_1, 2: _version_2}
    if data.get("version", 1) not in readers:
        raise ValueError(f"{path} has version {data['version']}, and this check reads 1 and 2")
    owner, others = readers[data.get("version", 1)](data)
    if not others:
        raise ValueError(f"{path} names nobody but the owner")
    known: list[dict[str, str]] = []
    for who in (owner, *others):
        if not who.headers:
            raise ValueError(f"{path} has no headers for {who.name}")
        if who.headers in known:
            raise ValueError(f"{path} has the same headers for {who.name} and another identity")
        known.append(who.headers)
    return Seeds(owner, others, data.get("params") or {}, data.get("routes") or {})
