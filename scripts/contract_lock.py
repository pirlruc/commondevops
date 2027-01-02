#!/usr/bin/env python3
# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Pin contract files that another repository releases (GS-CONTRACT-001, APP-HTTP-004).

A lock file names the source repository, a release tag, and the SHA-256 of each
copied file. The script needs only Python and, for the network commands, ``gh``.

  contract_lock.py check             committed files match the lock (no network)
  contract_lock.py check --release   the files also match the named release
  contract_lock.py update TAG        fetch the files of TAG and move the lock
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path, PurePosixPath

DEFAULT_LOCK = "contract.lock.json"
ASSET = "asset:"
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+/-]*")
DIGEST = re.compile(r"[0-9a-f]{64}")


class LockError(Exception):
    """The lock or a contract file cannot be used."""


@dataclass(frozen=True)
class Entry:
    """One copied file: where it comes from, where it goes, and its digest."""

    source: str
    path: str
    sha256: str


@dataclass(frozen=True)
class Lock:
    """The validated lock file."""

    repository: str
    tag: str
    files: list[Entry]


@dataclass(frozen=True)
class Arguments:
    """The parsed command line."""

    root: Path
    lock: str
    command: str
    release: bool
    tag: str


def digest(data: bytes) -> str:
    """SHA-256 as lowercase hex."""
    return hashlib.sha256(data).hexdigest()


def relative(value: object, name: str) -> str:
    """A path that stays inside its repository."""
    if not isinstance(value, str) or not value:
        raise LockError(f"{name} must be a non-empty string")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        raise LockError(f"{name} must stay inside the repository: {value}")
    return value


def matching(pattern: re.Pattern[str], value: object, name: str) -> str:
    """A string that matches the whole pattern."""
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise LockError(f"{name} is not valid: {value!r}")
    return value


def read_entry(item: object) -> Entry:
    """One validated file entry."""
    if not isinstance(item, dict):
        raise LockError("each entry of files must be an object")
    fields: dict[str, object] = item
    source = fields.get("source")
    bare = source.removeprefix(ASSET) if isinstance(source, str) else source
    relative(bare, "source")
    return Entry(
        source=str(source),
        path=relative(fields.get("path"), "path"),
        sha256=matching(DIGEST, fields.get("sha256"), "sha256"),
    )


def read_json(path: Path) -> object:
    """The parsed lock file."""
    try:
        doc: object = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise LockError(f"cannot read {path}: {error.strerror}") from error
    except json.JSONDecodeError as error:
        raise LockError(f"{path} is not JSON: {error}") from error
    return doc


def load(path: Path) -> Lock:
    """Read and validate the lock."""
    doc = read_json(path)
    fields: dict[str, object] = doc if isinstance(doc, dict) else {}
    items = fields.get("files")
    if not isinstance(items, list) or not items:
        raise LockError(f"{path} needs repository, tag, and at least one entry in files")
    entries: list[object] = items
    files = [read_entry(item) for item in entries]
    if len({entry.path for entry in files}) != len(files):
        raise LockError("two entries write the same path")
    return Lock(
        repository=matching(REPOSITORY, fields.get("repository"), "repository"),
        tag=matching(TAG, fields.get("tag"), "tag"),
        files=files,
    )


def fetch(repository: str, tag: str, source: str) -> bytes:
    """Contents of one file of a release: a release asset, or a file at the tag."""
    if source.startswith(ASSET):
        name = source.removeprefix(ASSET)
        command = ["gh", "release", "download", tag, "-R", repository, "-p", name, "-O", "-"]
    else:
        url = f"repos/{repository}/contents/{source}?ref=refs/tags/{tag}"
        command = ["gh", "api", "-H", "Accept: application/vnd.github.raw", url]
    try:
        return subprocess.run(command, check=True, capture_output=True).stdout
    except FileNotFoundError as error:
        raise LockError("gh is required to read a release") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode(errors="replace").strip()
        raise LockError(f"cannot read {source} of {repository} {tag}: {detail}") from error


def local_problems(root: Path, lock: Lock) -> list[str]:
    """Committed files that differ from the lock."""
    out = []
    for entry in lock.files:
        path = root / entry.path
        if not path.is_file():
            out.append(f"{entry.path} is missing")
        elif digest(path.read_bytes()) != entry.sha256:
            out.append(f"{entry.path} does not match the lock")
    return out


def release_problems(lock: Lock) -> list[str]:
    """Lock entries that differ from the release they name."""
    return [
        f"{entry.source} of {lock.repository} {lock.tag} does not match the lock"
        for entry in lock.files
        if digest(fetch(lock.repository, lock.tag, entry.source)) != entry.sha256
    ]


def check(root: Path, lock_path: Path, release: bool) -> int:
    """Compare the committed files with the lock, and with the release on request."""
    lock = load(lock_path)
    found = local_problems(root, lock)
    if release:
        found += release_problems(lock)
    for item in found:
        print(f"error: {item}", file=sys.stderr)
    if found:
        return 1
    print(f"{len(lock.files)} contract file(s) match {lock.repository} {lock.tag}")
    return 0


def update(root: Path, lock_path: Path, tag: str) -> int:
    """Move the lock to TAG. Nothing is written when a fetch fails."""
    lock = load(lock_path)
    tag = matching(TAG, tag, "tag")
    contents = [fetch(lock.repository, tag, entry.source) for entry in lock.files]
    files = [
        replace(entry, sha256=digest(data))
        for entry, data in zip(lock.files, contents, strict=True)
    ]
    for entry, data in zip(files, contents, strict=True):
        path = root / entry.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    moved = replace(lock, tag=tag, files=files)
    lock_path.write_text(json.dumps(asdict(moved), indent=2) + "\n", encoding="utf-8")
    print(f"moved {len(contents)} contract file(s) to {lock.repository} {tag}")
    return 0


def parse(argv: list[str] | None) -> Arguments:
    """Read the command line into typed arguments."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--lock", default=DEFAULT_LOCK, help="path of the lock below --root")
    commands = parser.add_subparsers(dest="command", required=True)
    checker = commands.add_parser("check")
    checker.add_argument("--release", action="store_true", help="also compare with the release")
    commands.add_parser("update").add_argument("tag")
    namespace = parser.parse_args(argv)
    return Arguments(
        root=Path(namespace.root),
        lock=str(namespace.lock),
        command=str(namespace.command),
        release=bool(getattr(namespace, "release", False)),
        tag=str(getattr(namespace, "tag", "")),
    )


def main(argv: list[str] | None = None) -> int:
    """Run one command."""
    args = parse(argv)
    lock_path = args.root / args.lock
    try:
        if args.command == "update":
            return update(args.root, lock_path, args.tag)
        return check(args.root, lock_path, args.release)
    except LockError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
