#!/usr/bin/env python3
"""Collect the files of a release and write a checksum for each one (REL-PUB-003).

``artifact`` takes files from a downloaded workflow artifact. ``static`` takes
tracked files of the tag. Both release workflows and the rehearsal use this file,
so a rehearsal selects what the release will publish.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def listed(text: str) -> list[str]:
    """Return the names of a multi-line input, without blanks and comments."""
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def _files(folder: Path) -> list[Path]:
    """Return every file below a folder."""
    return sorted(filter(Path.is_file, folder.rglob("*")))


def _keys(folder: Path, path: Path) -> set[str]:
    """Return the names that select a file."""
    return {path.relative_to(folder).as_posix(), path.name}


def from_artifact(folder: Path, names: list[str]) -> list[Path]:
    """Return the files of an artifact that a name selects.

    Args:
        folder: The downloaded artifact.
        names: Paths or file names inside it. Empty selects every file.

    Raises:
        ValueError: A name selects nothing.
    """
    files = [path for path in _files(folder) if path.suffix != ".sha256"]
    if not names:
        return files
    chosen = [path for path in files if _keys(folder, path) & set(names)]
    if missing := set(names).difference(*(_keys(folder, path) for path in chosen)):
        raise ValueError(f"{', '.join(sorted(missing))} is not in the release artifact")
    return chosen


def tracked(names: list[str]) -> list[Path]:
    """Return tracked files of the current checkout.

    Raises:
        ValueError: A path is missing or not tracked.
    """
    for name in names:
        command = ["git", "ls-files", "--error-unmatch", "--", name]
        known = subprocess.run(command, capture_output=True, check=False).returncode == 0
        if not known or not Path(name).is_file():
            raise ValueError(f"{name} is not a tracked file of the tag")
    return [Path(name) for name in names]


def publish(files: list[Path], target: Path) -> None:
    """Copy each file and write ``<name>.sha256`` beside it.

    Raises:
        ValueError: There is no file, or two files have the same name.
    """
    if not files:
        raise ValueError("the release has no files")
    target.mkdir(parents=True, exist_ok=True)
    for source in files:
        copy = target / source.name
        if copy.exists():
            raise ValueError(f"duplicate file name {source.name} in the release")
        shutil.copyfile(source, copy)
        digest = hashlib.sha256(copy.read_bytes()).hexdigest()
        (target / f"{source.name}.sha256").write_text(f"{digest}  {source.name}\n", encoding="utf-8")
        print(f"{digest}  {source.name}")


def main(argv: list[str]) -> int:
    """Collect the files of one source."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["artifact", "static"])
    parser.add_argument("--names", default="", help="One name per line")
    parser.add_argument("--folder", type=Path, default=Path("release-attach"), help="The downloaded artifact")
    parser.add_argument("--extra", type=Path, nargs="*", default=[], help="Generated files to add")
    parser.add_argument("--target", type=Path, default=Path("release-out"))
    options = parser.parse_args(argv)
    names = listed(options.names)
    try:
        found = from_artifact(options.folder, names) if options.source == "artifact" else tracked(names)
        publish([*found, *options.extra], options.target)
    except ValueError as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
