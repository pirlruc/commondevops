#!/usr/bin/env python3
# Vendored from github-scaffold 1.23.0 scripts/contract_lock.py, so the token of a caller
# does not need to read that private repository. check-ci-local.sh compares the two.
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
from pathlib import Path, PurePosixPath
from typing import Any

DEFAULT_LOCK = "contract.lock.json"
ASSET = "asset:"
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+/-]*")
DIGEST = re.compile(r"[0-9a-f]{64}")


class LockError(Exception):
    """The lock or a contract file cannot be used."""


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


def read_entry(item: object) -> dict[str, str]:
    """One validated file entry."""
    if not isinstance(item, dict):
        raise LockError("each entry of files must be an object")
    source = item.get("source")
    bare = source.removeprefix(ASSET) if isinstance(source, str) else source
    relative(bare, "source")
    return {
        "source": str(source),
        "path": relative(item.get("path"), "path"),
        "sha256": matching(DIGEST, item.get("sha256"), "sha256"),
    }


def read_json(path: Path) -> object:
    """The parsed lock file."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise LockError(f"cannot read {path}: {error.strerror}") from error
    except json.JSONDecodeError as error:
        raise LockError(f"{path} is not JSON: {error}") from error


def load(path: Path) -> dict[str, Any]:
    """Read and validate the lock."""
    doc = read_json(path)
    if not isinstance(doc, dict) or not isinstance(doc.get("files"), list) or not doc["files"]:
        raise LockError(f"{path} needs repository, tag, and at least one entry in files")
    files = [read_entry(item) for item in doc["files"]]
    if len({entry["path"] for entry in files}) != len(files):
        raise LockError("two entries write the same path")
    return {
        "repository": matching(REPOSITORY, doc.get("repository"), "repository"),
        "tag": matching(TAG, doc.get("tag"), "tag"),
        "files": files,
    }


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


def local_problems(root: Path, lock: dict[str, Any]) -> list[str]:
    """Committed files that differ from the lock."""
    out = []
    for entry in lock["files"]:
        path = root / entry["path"]
        if not path.is_file():
            out.append(f"{entry['path']} is missing")
        elif digest(path.read_bytes()) != entry["sha256"]:
            out.append(f"{entry['path']} does not match the lock")
    return out


def release_problems(lock: dict[str, Any]) -> list[str]:
    """Lock entries that differ from the release they name."""
    repository, tag = lock["repository"], lock["tag"]
    return [
        f"{entry['source']} of {repository} {tag} does not match the lock"
        for entry in lock["files"]
        if digest(fetch(repository, tag, entry["source"])) != entry["sha256"]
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
    print(f"{len(lock['files'])} contract file(s) match {lock['repository']} {lock['tag']}")
    return 0


def update(root: Path, lock_path: Path, tag: str) -> int:
    """Move the lock to TAG. Nothing is written when a fetch fails."""
    lock = load(lock_path)
    lock["tag"] = matching(TAG, tag, "tag")
    contents = [fetch(lock["repository"], tag, entry["source"]) for entry in lock["files"]]
    for entry, data in zip(lock["files"], contents, strict=True):
        entry["sha256"] = digest(data)
        path = root / entry["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"moved {len(contents)} contract file(s) to {lock['repository']} {tag}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run one command."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--lock", default=DEFAULT_LOCK, help="path of the lock below --root")
    commands = parser.add_subparsers(dest="command", required=True)
    checker = commands.add_parser("check")
    checker.add_argument("--release", action="store_true", help="also compare with the release")
    commands.add_parser("update").add_argument("tag")
    args = parser.parse_args(argv)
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
