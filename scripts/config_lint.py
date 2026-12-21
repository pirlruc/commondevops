#!/usr/bin/env python3
"""Check configuration files before a service reads them (CI-035).

YAML, JSON, and TOML files have to parse, and a key may appear only once in an
object. A schema line ``glob=schema.json`` also checks the content. A pattern that
matches no file fails, because a typo would otherwise pass for ever.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml
from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for


class UniqueLoader(yaml.SafeLoader):
    """A loader that rejects a repeated key and accepts the tags of other tools."""


def _mapping(loader: UniqueLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    """Build a mapping, or fail on a repeated key. A merge key may repeat."""
    seen = []
    for key in (key for key, _ in node.value if key.tag != "tag:yaml.org,2002:merge"):
        name = loader.construct_object(key, deep=True)
        if name in seen:
            raise ValueError(f"line {key.start_mark.line + 1}: repeated key {name}")
        seen.append(name)
    loader.flatten_mapping(node)
    return loader.construct_mapping(node, deep=True)


def _tagged(loader: UniqueLoader, _tag: str, node: yaml.Node) -> Any:
    """Return the value below a tag such as ``!vault`` or ``!reference``."""
    if isinstance(node, yaml.MappingNode):
        return _mapping(loader, node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    return node.value


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)
UniqueLoader.add_multi_constructor("!", _tagged)


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, or fail on a repeated key."""
    names = [name for name, _ in pairs]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ValueError(f"repeated key {', '.join(repeated)}")
    return dict(pairs)


def _read_yaml(text: str) -> list[Any]:
    """Return every document of a YAML file."""
    loader = UniqueLoader(text)
    documents = []
    try:
        while loader.check_data():
            documents.append(loader.get_data())
    finally:
        loader.dispose()
    return documents


READERS: dict[str, Callable[[str], list[Any]]] = {
    ".json": lambda text: [json.loads(text, object_pairs_hook=_object)],
    ".toml": lambda text: [tomllib.loads(text)],
    ".yaml": _read_yaml,
    ".yml": _read_yaml,
}


def read_documents(path: Path) -> list[Any]:
    """Return the documents of a file.

    Raises:
        ValueError: The file type is not known, or the file does not parse.
    """
    reader = READERS.get(path.suffix)
    if not reader:
        raise ValueError(f"{path.suffix or 'no extension'} is not one of {', '.join(READERS)}")
    try:
        return reader(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(str(error).replace("\n", " ")) from error


def matches(root: Path, pattern: str) -> list[Path]:
    """Return the files of a pattern.

    Raises:
        ValueError: The pattern matches nothing.
    """
    found = sorted(path for path in root.glob(pattern) if path.is_file())
    if not found:
        raise ValueError(f"{pattern} matches no file")
    return found


def schema_problems(root: Path, line: str) -> list[str]:
    """Check the files of one schema line.

    Args:
        root: Folder that the patterns start in.
        line: ``glob=schema.json``.

    Raises:
        ValueError: The line or the schema cannot be used.
    """
    pattern, found, name = line.partition("=")
    if not found:
        raise ValueError(f"'{line}' is not glob=schema")
    schema = read_documents(root / name)[0]
    kind = validator_for(schema)
    try:
        kind.check_schema(schema)
    except SchemaError as error:
        raise ValueError(f"{name} is not a valid schema: {error.message}") from error
    return [
        f"{path.relative_to(root)}: {error.json_path}: {error.message}"
        for path in matches(root, pattern)
        for document in read_documents(path)
        for error in kind(schema).iter_errors(document)
    ]


def syntax_problems(root: Path, pattern: str) -> list[str]:
    """Return the files of a pattern that do not parse."""
    problems = []
    files = matches(root, pattern)
    for path in files:
        try:
            read_documents(path)
        except ValueError as error:
            problems.append(f"{path.relative_to(root)}: {error}")
    print(f"{pattern}: {len(files)} files")
    return problems


def _collect(check: Callable[[Path, str], list[str]], root: Path, text: str) -> list[str]:
    """Run a check for each line and keep going after a line that fails."""
    problems = []
    for line in filter(None, map(str.strip, text.splitlines())):
        try:
            problems += check(root, line)
        except (OSError, ValueError) as error:
            problems.append(f"{line}: {error}")
    return problems


def main(argv: list[str]) -> int:
    """Check the syntax, then the schemas."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--files", default="", help="One glob per line")
    parser.add_argument("--schemas", default="", help="One glob=schema per line")
    options = parser.parse_args(argv)
    if not (options.files + options.schemas).strip():
        print("::error::name at least one file or schema")
        return 1
    problems = _collect(syntax_problems, options.root, options.files) + _collect(schema_problems, options.root, options.schemas)
    print(*(f"::error::{problem}" for problem in problems), sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
