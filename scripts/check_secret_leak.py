#!/usr/bin/env python3
"""Search what a server kept for marked values (APP-LOG-001).

The caller enters unique made-up values in an end-to-end test and lists them,
one ``name=value`` per line. Each source is a file or a folder: a database dump,
container logs, captured mail. The search knows the plain value, its hexadecimal
form, its base64 forms, its percent-encoded forms, and gzip files. It finds no other encoding, so a pass is
not proof for a value that the server encrypts, splits, or compresses otherwise.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import re
import sys
import zlib
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import quote, quote_plus

SHORTEST = 8


def forms(value: str) -> dict[str, re.Pattern[bytes]]:
    """Return a pattern for each form of a value.

    Base64 depends on the position of the value in the encoded text. For each of
    the three positions the pattern has the characters that only the value sets.
    """
    data = value.encode()
    encoded = []
    for shift in range(3):
        text = base64.b64encode(b"\0" * shift + data)
        first = (shift * 8 + 5) // 6
        last = (shift + len(data)) * 8 // 6
        encoded.append(text[first:last])
    either = b"|".join(re.escape(part) for part in encoded)
    # The URL-safe alphabet has - and _ where the standard one has + and /.
    either = either.replace(rb"\+", b"[+-]").replace(b"/", b"[/_]")
    patterns = {
        "plain": re.compile(re.escape(data), re.IGNORECASE),
        "hexadecimal": re.compile(data.hex().encode(), re.IGNORECASE),
        "base64": re.compile(either),
    }
    # Clients differ in what they leave as it is: a path keeps "/", JavaScript keeps !*'(),
    # and a form writes a space as "+".
    written = {quote(value, safe=""), quote(value), quote(value, safe="!*'()"), quote_plus(value, safe=""), quote_plus(value, safe="*")}
    if encoded_forms := b"|".join(re.escape(text.encode()) for text in sorted(written - {value})):
        patterns["percent-encoded"] = re.compile(encoded_forms, re.IGNORECASE)
    return patterns


def read_markers(path: Path) -> dict[str, str]:
    """Return the marked values by name.

    Raises:
        ValueError: There is no marker, or a value is too short to be unique.
    """
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    markers = {}
    for number, line in enumerate(lines, 1):
        name, _, value = line.partition("=")
        if not name or len(value) < SHORTEST:
            raise ValueError(f"marker {number} is not name=value with {SHORTEST} characters or more")
        markers[name] = value
    if not markers:
        raise ValueError(f"{path} has no marker")
    return markers


def _files(source: Path) -> Iterator[Path]:
    """Yield the files of a source in a fixed order."""
    yield from [source] if source.is_file() else sorted(path for path in source.rglob("*") if path.is_file())


def read_file(path: Path) -> bytes:
    """Return the content of a file, and of a gzip file also its text.

    Raises:
        ValueError: A gzip file is damaged, so its text cannot be searched.
    """
    data = path.read_bytes()
    if not data.startswith(b"\x1f\x8b"):
        return data
    try:
        return data + gzip.decompress(data)
    except (OSError, EOFError, zlib.error) as error:
        raise ValueError(f"{path} is a damaged gzip file") from error


def search(source: Path, markers: dict[str, str]) -> tuple[int, list[str]]:
    """Search one source.

    Args:
        source: File or folder.
        markers: Marked values by name.

    Returns:
        The number of bytes read, and one line per match without its content.
    """
    patterns = {name: forms(value) for name, value in markers.items()}
    size, found = 0, []
    for path in _files(source):
        data = read_file(path)
        size += len(data)
        found += [
            f"{path} has the marker {name} ({form})"
            for name, by_form in patterns.items()
            for form, pattern in by_form.items()
            if pattern.search(data)
        ]
    return size, found


def self_test() -> list[str]:
    """Return the forms that the search misses in planted text. Empty is a pass."""
    value = "Marker+Value/042?>"
    planted = {
        "plain": value.lower().encode(),
        "hexadecimal": value.encode().hex().upper().encode(),
        "base64": b" ".join(base64.b64encode(b"x" * n + value.encode() + b"tail") for n in range(3)),
        "percent-encoded": quote(value, safe="").encode(),
    }
    patterns = forms(value)
    missed = [form for form, text in planted.items() if not patterns[form].search(b"a " + text + b" z")]
    return missed + [form for form, pattern in patterns.items() if pattern.search(b"no marker here")]


def find_problems(markers_file: Path, sources: list[Path]) -> list[str]:
    """Search every source and report what it read.

    Raises:
        ValueError: There is no source, or a file cannot be read as expected.
    """
    markers = read_markers(markers_file)
    if not sources:
        raise ValueError("name at least one source")
    problems = []
    for source in sources:
        size, found = search(source, markers) if source.exists() else (0, [])
        print(f"{source}: {size} bytes")
        problems += found if size else [f"{source} is missing or empty, so nothing was searched"]
    return problems


def main(argv: list[str]) -> int:
    """Run the self-test, then the search."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markers", type=Path, required=True)
    parser.add_argument("--sources", required=True, help="One file or folder per line")
    options = parser.parse_args(argv)
    sources = [Path(line.strip()) for line in options.sources.splitlines() if line.strip()]
    missed = self_test()
    try:
        problems = [f"the self-test failed for: {', '.join(missed)}"] if missed else find_problems(options.markers, sources)
    except (OSError, ValueError) as error:
        problems = [str(error)]
    print(*(f"::error::{problem}" for problem in problems), sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
