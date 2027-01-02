#!/usr/bin/env python3
"""Fail a pull request that adds a dependency under a denied license (SC-LIC-001).

actions/dependency-review-action reads ``X-or-later`` as ``X+`` and ``X-only`` as
``X``, so a deny of ``GPL-2.0-only`` fails a ``GPL-2.0-or-later`` package, and
one of ``GPL-2.0-only`` passes ``GPL-2.0-only AND MIT``. The workflow therefore
gives the action no deny list and runs this check on the same comparison. The
names are matched as ``license_gate.py`` matches them.

Every deny entry is an id of ``spdx-license-ids.txt``, the list of the pinned
action, so a typo cannot deny nothing (CI-035). The old names are in it. An
``id+`` and a ``LicenseRef-`` of the caller are accepted too.

``DENY_LICENSES`` is the comma-separated list. ``ALLOW_LICENSES`` has to be
empty then, as the action requires. ``gh`` reads with ``GH_TOKEN``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from license_gate import UNKNOWN, denied, expression_hits

# The dependency graph cuts a license after this many characters.
CUT = 255
_OWN_ID = re.compile(r"licenseref-[a-z0-9.-]+")
# SPDX no longer has these names. A bare one means "-only", and "+" means "-or-later".
_OLD_GNU = re.compile(r"(?<![\w.-])((?:a|l)?gpl-\d\.\d|gfdl-\d\.\d)(\+?)(?![\w.+-])", re.IGNORECASE)


def current_names(text: str) -> str:
    """Return ``text`` with the old GNU names replaced by the current ones."""
    return _OLD_GNU.sub(lambda found: f"{found[1]}{'-or-later' if found[2] else '-only'}", text)


def known_ids() -> set[str]:
    """Return the lowercase SPDX license ids."""
    text = Path(__file__).with_name("spdx-license-ids.txt").read_text(encoding="utf-8")
    return {line.lower() for line in text.splitlines() if not line.startswith("#")}


def require_ids(entries: list[str]) -> None:
    """Raise ValueError for an empty list, and for an entry that names no license."""
    if not entries:
        raise ValueError("deny_licenses names no license")
    known = known_ids()
    unknown = [e for e in entries if e.removesuffix("+") not in known and not _OWN_ID.fullmatch(e)]
    if unknown:
        raise ValueError(f"deny_licenses takes SPDX license ids, not {', '.join(map(repr, unknown))}")


def deny_list(raw: str) -> list[str]:
    """Return the lowercase deny entries.

    Args:
        raw: Comma-separated license ids.

    Raises:
        ValueError: There is no entry, or one is not a license id.
    """
    entries = [part.strip().lower() for part in raw.split(",") if part.strip()]
    require_ids(entries)
    # "gpl-2.0" stays: it covers both forms, as a prefix does in license_gate.py.
    return [current_names(entry) if entry.endswith("+") else entry for entry in entries]


def gh(*args: str) -> subprocess.CompletedProcess[str]:
    """Run ``gh api``."""
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=False)


def comparison(repository: str, base: str, head: str) -> list[dict[str, Any]]:
    """Return every dependency change between two commits.

    Raises:
        RuntimeError: The dependency graph did not answer.
    """
    done = gh("--paginate", f"repos/{repository}/dependency-graph/compare/{base}...{head}", "--jq", ".[]")
    if done.returncode:
        raise RuntimeError(f"the dependency comparison failed: {done.stderr.strip()}")
    return [json.loads(line) for line in done.stdout.splitlines() if line.strip()]


def repository_license(url: str) -> str | None:
    """Return the license that GitHub names for a source repository, or None."""
    parts = urlsplit(url)
    names = parts.path.split("/")
    if parts.netloc != "github.com" or len(names) < 3:
        return None
    done = gh(f"repos/{names[1]}/{names[2]}/license", "--jq", ".license.spdx_id")
    return None if done.returncode else done.stdout.strip() or None


def license_of(change: dict[str, Any]) -> str | None:
    """Return the license of one change, asking its repository as the action does."""
    text = change.get("license")
    url = change.get("source_repository_url")
    cut = text is not None and len(text) == CUT and expression_hits(text, []) is None
    if url and (text is None or cut):
        text = repository_license(url)
    return None if text in UNKNOWN else text


def finding(label: str, text: str, deny_l: list[str]) -> str:
    """Return why one license fails, or an empty string."""
    name = current_names(text)
    if expression_hits(name, []) is None:
        return f"{label}: {text!r} is not an SPDX expression, so it cannot be compared"
    hits = denied(name, deny_l)
    return f"{label}: {text} (denied: {', '.join(sorted(hits))})" if hits else ""


def findings(changes: list[dict[str, Any]], deny_l: list[str]) -> list[str]:
    """Return one line for each added runtime dependency that fails."""
    found = []
    for change in changes:
        if change["change_type"] != "added" or (change.get("scope") or "runtime") != "runtime":
            continue
        label = f"{change['manifest']}: {change['name']}@{change['version']}"
        text = license_of(change)
        if text is None:
            print(f"notice: no license found for {label}")
        elif line := finding(label, text, deny_l):
            found.append(line)
    return found


def main(argv: list[str]) -> int:
    """Compare the dependencies of a pull request with the deny list.

    Returns:
        0 for no finding, 1 for a finding, and 2 when nothing could be checked.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, help="owner/name")
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    options = parser.parse_args(argv)
    try:
        if os.environ.get("ALLOW_LICENSES", "").strip():
            raise ValueError("deny_licenses and allow_licenses cannot both be set")
        deny_l = deny_list(os.environ.get("DENY_LICENSES", ""))
        found = findings(comparison(options.repository, options.base, options.head), deny_l)
    except (ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if found:
        print("Denied licenses in the added dependencies:", *found, sep="\n  ", file=sys.stderr)
        return 1
    print("no added dependency has a denied license")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
