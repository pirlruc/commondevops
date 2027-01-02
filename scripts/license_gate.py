#!/usr/bin/env python3
"""Fail if SPDX SBOM contains a denied license (SPDX id match, case-insensitive).

A deny entry matches a whole id, or the start of an id before a suffix: a deny of
``AGPL-3.0`` covers ``AGPL-3.0-only``, and one of ``GPL`` does not cover
``LGPL-2.1``. ``A OR B`` passes when one side has no hit. Text that is no SPDX
expression is searched as a whole.

Deny list resolution order:

1. ``LICENSE_DENY_LIST`` env (JSON array string) when non-empty and not ``[]``
2. ``license_deny_list`` from ``scripts/supply-chain.profile.thresholds.yml``
   (or ``THRESHOLDS_PATH`` override)

Fail closed: when the env deny list is empty/absent and the thresholds file is
missing or unreadable, exit non-zero instead of allowing everything.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

UNKNOWN = ('NOASSERTION', 'NONE')
_TOKEN = re.compile(r'[()]|[^\s()]+')
_OPERATORS = ('(', ')', 'AND', 'OR', 'WITH')
# A character of a glob, a regular expression, or a list. LICENSE_OWN_PACKAGE is one exact name.
_NOT_IN_A_NAME = re.compile(r'[\s,*?\[\]{}()|^$\\]')


def _parse_deny_list(raw: str) -> list[str]:
    """Return normalized lowercase deny entries from a JSON array string.

    Only string entries are used; ``null``, numbers, and other types are skipped so malformed
    values cannot become accidental patterns (e.g. ``"none"`` from ``null``).
    """
    deny = json.loads(raw)
    if not isinstance(deny, list):
        raise TypeError('LICENSE_DENY_LIST must be a JSON array')

    out: list[str] = []
    for x in deny:
        if isinstance(x, str):
            s = x.lower().strip()
            if s:
                out.append(s)

    return out


def _deny_from_thresholds(path: Path) -> list[str]:
    """Parse ``license_deny_list`` from a simple YAML thresholds file.

    Raises ``FileNotFoundError`` when ``path`` is missing so callers can fail closed.
    """
    if not path.is_file():
        raise FileNotFoundError(str(path))

    text = path.read_text(encoding='utf-8', errors='replace')
    # Match: license_deny_list: []  or  license_deny_list: ["GPL", "AGPL"]
    m = re.search(r'^license_deny_list:\s*(\[[^\]]*\])\s*(?:#.*)?$', text, flags=re.MULTILINE)
    if not m:
        raise ValueError(f'license_deny_list key missing in {path}')
    try:
        return _parse_deny_list(m.group(1))
    except (json.JSONDecodeError, ValueError) as e:
        raise ValueError(f'invalid license_deny_list in {path}: {e}') from e


def _resolve_deny_list() -> list[str]:
    """Env override wins; empty/``[]`` falls back to guardrails thresholds (fail closed)."""
    raw = os.environ.get('LICENSE_DENY_LIST', '').strip()
    if raw and raw != '[]':
        return _parse_deny_list(raw)

    thr = Path(
        os.environ.get(
            'THRESHOLDS_PATH',
            'scripts/supply-chain.profile.thresholds.yml',
        )
    )
    return _deny_from_thresholds(thr)


def _is_excluded(name: str) -> bool:
    """Return true when LICENSE_GATE_EXCLUDE names this package exactly."""
    raw = os.environ.get('LICENSE_GATE_EXCLUDE', '')
    names = {part.strip() for part in raw.split(',') if part.strip()}
    return name in names


def _matches(entry: str, text: str) -> bool:
    """Return whether one deny entry names a license id of ``text``.

    A ``LicenseRef-`` id is free text that joins words with "-", so an entry can
    start after any of them.
    """
    inside = 'a-z0-9' if 'licenseref-' in text else 'a-z0-9.-'
    return re.search(rf'(?<![{inside}]){re.escape(entry)}(?![a-z0-9])', text) is not None


def _atom(tokens: list[str], deny_l: list[str]) -> set[str]:
    """Read one id, with its exception, or a group in parentheses. Return its hits."""
    token = tokens.pop(0)
    if token == '(':
        hits = _either(tokens, deny_l)
        if tokens.pop(0) != ')':
            raise ValueError('a group does not close')
        return hits
    if token in _OPERATORS:
        raise ValueError(f'{token} is no license id')
    text = token
    if tokens[:1] == ['WITH']:
        text = f'{token} {tokens.pop(0)} {tokens.pop(0)}'
    return {entry for entry in deny_l if _matches(entry, text.lower())}


def _both(tokens: list[str], deny_l: list[str]) -> set[str]:
    """Read ``A AND B``. Every hit counts."""
    hits = _atom(tokens, deny_l)
    while tokens[:1] == ['AND']:
        del tokens[0]
        hits |= _atom(tokens, deny_l)
    return hits


def _either(tokens: list[str], deny_l: list[str]) -> set[str]:
    """Read ``A OR B``. One side without a hit can be chosen, so there is none."""
    sides = [_both(tokens, deny_l)]
    while tokens[:1] == ['OR']:
        del tokens[0]
        sides.append(_both(tokens, deny_l))
    return set().union(*sides) if all(sides) else set()


def expression_hits(expression: str, deny_l: list[str]) -> set[str] | None:
    """Return the deny entries that ``expression`` cannot avoid, or None when it is no SPDX expression."""
    tokens = _TOKEN.findall(expression)
    try:
        hits = _either(tokens, deny_l)
    except (IndexError, ValueError):
        return None
    return None if tokens else hits


def denied(expression: str, deny_l: list[str]) -> set[str]:
    """Return the lowercase deny entries that one license field cannot avoid."""
    hits = expression_hits(expression, deny_l)
    if hits is None:
        # No SPDX expression, so no choice can be read from it.
        return {entry for entry in deny_l if _matches(entry, expression.lower())}
    return hits


def _package_license_text(pkg: object) -> tuple[str, list[str]] | None:
    """Extract ``(name, license_fields)`` from an SPDX package mapping.

    Args:
        pkg: Raw element from an SPDX ``packages`` list.

    Returns:
        ``(name, license_fields)`` when the package has a non-excluded license,
        otherwise None.
    """
    if not isinstance(pkg, dict):
        return None
    # syft puts NOASSERTION in licenseConcluded and the license in licenseDeclared.
    fields = [pkg.get(key) for key in ('licenseConcluded', 'licenseDeclared')]
    known = list(dict.fromkeys(str(value) for value in fields if value and value not in UNKNOWN))
    if not known:
        return None
    name = str(pkg.get('name', '?'))
    if _is_excluded(name):
        return None
    return name, known


def _package_license_hit(pkg: object, deny_l: list[str]) -> str | None:
    """Return a hit string when one SPDX package matches any deny pattern.

    Args:
        pkg: Raw element from an SPDX ``packages`` list.
        deny_l: Lowercase deny entries.

    Returns:
        Human-readable finding string, or None when no deny pattern matches.
    """
    extracted = _package_license_text(pkg)
    if extracted is None:
        return None
    name, known = extracted
    hits = set().union(*(denied(value, deny_l) for value in known))
    matched = [d for d in deny_l if d in hits]
    if not matched:
        return None
    pat = ', '.join(f"'{m}'" for m in matched)
    return f'{name}: {" / ".join(known)} (matched deny pattern(s) {pat})'


def _find_license_hits(packages: list[Any], deny_l: list[str]) -> list[str]:
    """Collect human-readable hit strings for packages matching any deny pattern.

    Args:
        packages: List of SPDX package records.
        deny_l: Lowercase deny substrings.

    Returns:
        Formatted finding strings for every denied package.
    """
    return [hit for pkg in packages if (hit := _package_license_hit(pkg, deny_l)) is not None]


def _own_package_name() -> str | None:
    """Return LICENSE_OWN_PACKAGE, or None when it is a pattern and no exact name."""
    own = os.environ.get('LICENSE_OWN_PACKAGE', '')
    if _NOT_IN_A_NAME.search(own):
        print(f'error: LICENSE_OWN_PACKAGE is one exact package name, not {own!r}', file=sys.stderr)
        return None
    return own


def _load_config(thr: Path) -> tuple[list[str], str] | None:
    """Return the deny list and the own package name, or None when either is invalid."""
    deny_l = _load_deny_list(thr)
    own = _own_package_name()
    return None if deny_l is None or own is None else (deny_l, own)


def _without_own_package(packages: list[Any], own: str) -> list[Any] | None:
    """Return the packages without the caller's own one, or None when none has that name.

    The name goes to the log and to the job summary (SC-LIC-005).
    """
    rest = [pkg for pkg in packages if not (isinstance(pkg, dict) and pkg.get('name') == own)]
    if len(rest) == len(packages):
        print(f'error: the own package {own!r} is not in the SBOM', file=sys.stderr)
        return None
    print(f'license_gate: left out the own package {own!r}')
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a', encoding='utf-8') as out:
            out.write(f'License gate left out the own package `{own}`.\n')
    return rest


def _load_deny_list(thr: Path) -> list[str] | None:
    """Resolve and announce the effective deny list, returning None on config error.

    Args:
        thr: Fallback thresholds YAML path.

    Returns:
        Normalized deny substrings, or None when configuration is invalid.
    """
    raw = os.environ.get('LICENSE_DENY_LIST', '').strip()
    try:
        deny_l = _resolve_deny_list()
    except FileNotFoundError:
        print(
            f'error: thresholds file missing at {thr} and LICENSE_DENY_LIST is empty; '
            'failing closed (SC-LIC-001).',
            file=sys.stderr,
        )
        return None
    except (TypeError, ValueError) as e:
        print(f'Invalid license deny list / thresholds: {e}', file=sys.stderr)
        return None
    src = 'LICENSE_DENY_LIST env' if (raw and raw != '[]') else f'thresholds file {thr}'
    print(f'license_gate: effective deny list ({src}): {json.dumps(deny_l)}')
    return deny_l


def _load_sbom_packages(sbom: Path) -> list[Any] | None:
    """Read packages from ``sbom``, returning None when it has no package list.

    Args:
        sbom: Path to the SPDX JSON SBOM file.

    Returns:
        List of package dicts, or None for invalid JSON or a missing list.
    """
    try:
        data = json.loads(sbom.read_text(encoding='utf-8', errors='replace'))
    except json.JSONDecodeError as e:
        print(f'Invalid SPDX JSON at {sbom}: {e}', file=sys.stderr)
        return None
    packages = data.get('packages') if isinstance(data, dict) else None
    if not isinstance(packages, list):
        print(f'{sbom} has no package list, so no license was checked', file=sys.stderr)
        return None
    return packages


def main() -> int:
    """Entry point: reads ``SPDX_SBOM_PATH`` and deny list from env or thresholds."""
    sbom = Path(os.environ.get('SPDX_SBOM_PATH', 'quality-output/sbom-spdx.json'))
    thr = Path(
        os.environ.get(
            'THRESHOLDS_PATH',
            'scripts/supply-chain.profile.thresholds.yml',
        )
    )
    config = _load_config(thr)
    if config is None:
        return 2
    deny_l, own = config
    if not sbom.is_file():
        print(f'error: no SPDX SBOM at {sbom}, so no license was checked (CI-035)', file=sys.stderr)
        return 3
    packages = _load_sbom_packages(sbom)
    if packages is None:
        return 3
    if own and (packages := _without_own_package(packages, own)) is None:
        return 1
    hits = _find_license_hits(packages, deny_l)
    if hits:
        print('Denied licenses detected in SPDX SBOM:', file=sys.stderr)
        for h in hits:
            print(f'  - {h}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())  # pragma: no cover
