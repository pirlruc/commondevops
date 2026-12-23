"""Read and compare the stores of a backup and its restore (INFRA-DR-008)."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath

Counts = dict[str, dict[str, int]]


def read_stores(path: Path) -> dict[str, str]:
    """Return the path of each store below the backup folder.

    Args:
        path: JSON file of the caller: ``{"stores": {"database": "database.sql"}}``.

    Raises:
        ValueError: The file names no store, or a path that is shared or outside the folder.
    """
    stores = json.loads(path.read_text(encoding="utf-8")).get("stores")
    if not isinstance(stores, dict) or not stores:
        raise ValueError(f"{path} names no store")
    for name, place in stores.items():
        parts = PurePosixPath(place).parts
        if not parts or place.startswith("/") or ".." in parts:
            raise ValueError(f"the path of {name} is not below the backup folder: '{place}'")
    if len(set(stores.values())) < len(stores):
        raise ValueError(f"two stores of {path} have the same path")
    return stores


def difference(side: str, listed: set[str], stores: set[str]) -> str:
    """Return how the list of one script differs from the manifest, or an empty text.

    Args:
        side: ``backup`` or ``restore``.
        listed: Names that the script lists.
        stores: Names of the manifest.
    """
    missing = [f"does not name {name}" for name in sorted(stores - listed)]
    unknown = [f"names {name}, which is not in the manifest" for name in sorted(listed - stores)]
    return f"the {side} {' and '.join(missing + unknown)}" if missing or unknown else ""


def written(folder: Path, stores: dict[str, str]) -> list[str]:
    """Return what is wrong with the files of a backup.

    Args:
        folder: Folder that the backup wrote to.
        stores: Path of each store.
    """
    full, every = _files(folder)
    owners = {name: Path(place) for name, place in stores.items()}
    problems = [f"the backup wrote nothing for {name} at {place}" for name, place in owners.items() if not _below(place, full)]
    known = [file for place in owners.values() for file in _below(place, every)]
    return problems + [f"the backup wrote {file}, which belongs to no store" for file in every if file not in known]


def _files(folder: Path) -> tuple[list[Path], list[Path]]:
    """Return the files with content, and all files, relative to a folder."""
    found = sorted(path for path in folder.rglob("*") if path.is_file())
    full = [path.relative_to(folder) for path in found if path.stat().st_size]
    return full, [path.relative_to(folder) for path in found]


def _below(place: Path, files: list[Path]) -> list[Path]:
    """Return the files that are at a path or below it."""
    return [file for file in files if file.is_relative_to(place)]


def read_counts(text: str) -> Counts:
    """Return the rows of each table by store.

    Raises:
        ValueError: The text is not ``{"store": {"table": 1}}``.
    """
    found = json.loads(text)
    tables = list(found.values()) if isinstance(found, dict) else [None]
    if not all(isinstance(item, dict) and all(type(rows) is int for rows in item.values()) for item in tables):
        raise ValueError('the counts command did not print {"store": {"table": 1}}')
    return found


def compare(before: Counts, after: Counts) -> list[str]:
    """Return one line for each store whose rows changed between two stacks."""
    return [
        f"{name} had {json.dumps(rows, sort_keys=True)} and has {json.dumps(after.get(name), sort_keys=True)} after the restore"
        for name, rows in before.items()
        if after.get(name) != rows
    ]
