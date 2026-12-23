#!/usr/bin/env python3
"""Accept a CycloneDX file of the caller's build, or fail (CI-035).

The scanners report no finding for a file without a component, and they skip a
component without a package URL. So a file that is empty, missing, or in another
format would pass every gate.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _read(path: Path) -> dict[str, Any]:
    """Return the document.

    Raises:
        ValueError: The file is missing, or is not a CycloneDX document in JSON.
    """
    if not path.is_file():
        raise ValueError(f"there is no SBOM at {path}")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{path} is not JSON: {error}") from error
    if not isinstance(document, dict) or document.get("bomFormat") != "CycloneDX" or not document.get("specVersion"):
        raise ValueError(f"{path} is not a CycloneDX document")
    return document


def _flat(components: list[Any]) -> list[dict[str, Any]]:
    """Return the components and the ones inside them."""
    found = [item for item in components if isinstance(item, dict)]
    return found + [inner for item in found for inner in _flat(item.get("components") or [])]


def accept(path: Path) -> tuple[str, int, list[str]]:
    """Return the text of the file, its number of packages, and the names that no scanner can match.

    Args:
        path: File of the caller.

    Raises:
        ValueError: No component has a package URL.
    """
    document = _read(path)
    components = _flat(document.get("components") or [])
    packages = [item for item in components if item.get("purl")]
    if not packages:
        raise ValueError(f"{path} has no component with a package URL, so nothing would be scanned")
    unknown = [str(item.get("name")) for item in components if not item.get("purl") and item.get("type") == "library"]
    return json.dumps(document), len(packages), unknown


def main(argv: list[str]) -> int:
    """Copy the file to where the scan steps read it."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    options = parser.parse_args(argv)
    try:
        text, packages, unknown = accept(options.source)
    except ValueError as error:
        print(f"::error::{error}")
        return 1
    if unknown:
        print(f"::warning::{len(unknown)} libraries have no package URL and are not scanned: {', '.join(unknown[:20])}")
    options.target.parent.mkdir(parents=True, exist_ok=True)
    options.target.write_text(text, encoding="utf-8")
    print(f"{packages} packages from {options.source}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
