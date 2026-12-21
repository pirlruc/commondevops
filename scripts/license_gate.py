#!/usr/bin/env python3
"""Fail if SPDX SBOM contains a denied license (substring match, case-insensitive).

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


def _parse_deny_list(raw: str) -> list[str]:
    """Return normalized lowercase deny substrings from a JSON array string.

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


def _package_license_text(pkg: object) -> tuple[str, str] | None:
    """Extract ``(name, license_text)`` from an SPDX package mapping.

    Args:
        pkg: Raw element from an SPDX ``packages`` list.

    Returns:
        ``(name, license_text)`` when the package has a non-excluded license,
        otherwise None.
    """
    if not isinstance(pkg, dict):
        return None
    # syft puts NOASSERTION in licenseConcluded and the license in licenseDeclared.
    fields = [pkg.get(key) for key in ('licenseConcluded', 'licenseDeclared')]
    lic = ' / '.join(dict.fromkeys(str(value) for value in fields if value and value not in UNKNOWN))
    if not lic:
        return None
    name = str(pkg.get('name', '?'))
    if _is_excluded(name):
        return None
    return name, lic


def _package_license_hit(pkg: object, deny_l: list[str]) -> str | None:
    """Return a hit string when one SPDX package matches any deny pattern.

    Args:
        pkg: Raw element from an SPDX ``packages`` list.
        deny_l: Lowercase deny substrings.

    Returns:
        Human-readable finding string, or None when no deny pattern matches.
    """
    extracted = _package_license_text(pkg)
    if extracted is None:
        return None
    name, lic = extracted
    lics = lic.lower()
    matched = [d for d in deny_l if d and d in lics]
    if not matched:
        return None
    pat = ', '.join(f"'{m}'" for m in matched)
    return f'{name}: {lic} (matched deny pattern(s) {pat})'


def _find_license_hits(packages: list[Any], deny_l: list[str]) -> list[str]:
    """Collect human-readable hit strings for packages matching any deny pattern.

    Args:
        packages: List of SPDX package records.
        deny_l: Lowercase deny substrings.

    Returns:
        Formatted finding strings for every denied package.
    """
    return [hit for pkg in packages if (hit := _package_license_hit(pkg, deny_l)) is not None]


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
    deny_l = _load_deny_list(thr)
    if deny_l is None:
        return 2
    if not sbom.is_file():
        print(f'error: no SPDX SBOM at {sbom}, so no license was checked (CI-035)', file=sys.stderr)
        return 3
    packages = _load_sbom_packages(sbom)
    if packages is None:
        return 3
    hits = _find_license_hits(packages, deny_l)
    if hits:
        print('Denied licenses detected in SPDX SBOM:', file=sys.stderr)
        for h in hits:
            print(f'  - {h}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())  # pragma: no cover
