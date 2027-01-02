#!/usr/bin/env python3
# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
r"""Fail when a release filter misses the version tool's tag (GS-TAGFMT-001, REL-VER-004).

A workflow's ``on.push.tags`` is read from the parsed YAML and matched as GitHub matches it
(workflow syntax, "Filter pattern cheat sheet"): ``*`` is any run without ``/``, ``**`` is
any run, ``?`` and ``+`` repeat the preceding character zero or one and one or more times,
``[...]`` is one character of a set or range, and a leading ``!`` excludes. The patterns of
one list apply in order, and the last one that matches a tag decides. ``\`` makes the next
character literal. A pattern written as a regular expression fails. The list must select the
newest release tag of the repository too (REL-VER-004). ``tags`` together with ``tags-ignore``
fails, as GitHub refuses it. GitHub reads only the files directly under ``.github/workflows``.

Usage: ``python3 tag_glob.py [ROOT]``
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("error: check-tag-format needs PyYAML (python3 -c 'import yaml')")

_REGEX_CHARS = frozenset("\\^$(){")
_ESCAPE = re.compile(r"\\.", re.DOTALL)
_TOKEN = re.compile(r"\\.|\*\*|\*|\?|\+|\[(?:\\.|[^\]\\])*\]|.", re.DOTALL)
_CHAR = r"(\\.|.)"
_SET_ITEM = re.compile(f"{_CHAR}-{_CHAR}|{_CHAR}", re.DOTALL)
_WILDCARDS = {"**": ".*", "*": "[^/]*"}


def _literal(char: str) -> str:
    r"""Return one character, with its ``\`` escape removed, as a regular expression.

    Args:
        char (str): ``x`` or ``\x``.

    Returns:
        str: The literal.
    """
    return re.escape(char[-1])


def _class(token: str) -> str:
    """Translate ``[...]``: ranges stay ranges and every other character is literal.

    Args:
        token (str): The set with its brackets.

    Returns:
        str: The set as a regular expression.
    """
    parts = _SET_ITEM.findall(token[1:-1])
    items = [
        _literal(one) if one else f"{_literal(low)}-{_literal(high)}" for low, high, one in parts
    ]
    return f"[{''.join(items)}]"


def _atom(token: str) -> str:
    """Translate one token that is not a repetition.

    Args:
        token (str): A wildcard, a set or one character.

    Returns:
        str: The token as a regular expression.

    Raises:
        ValueError: A ``[`` without its ``]``.
    """
    if token in _WILDCARDS:
        return _WILDCARDS[token]
    if token == "[":
        raise ValueError("a [ has no ]")
    if token.startswith("["):
        return _class(token)
    if token == "\\":
        raise ValueError("a \\ escapes nothing")
    return _literal(token)


def compile_glob(pattern: str) -> re.Pattern[str]:
    """Translate a GitHub tag filter, without its ``!``, to a regular expression.

    Args:
        pattern (str): The filter.

    Returns:
        re.Pattern[str]: Use ``fullmatch`` on a tag name.

    Raises:
        ValueError: A ``?`` or ``+`` with nothing before it, or a broken set.
    """
    atoms: list[str] = []
    for token in _TOKEN.findall(pattern):
        if token not in {"?", "+"}:
            atoms.append(_atom(token))
        elif atoms:
            atoms[-1] = f"(?:{atoms[-1]}){token}"
        else:
            raise ValueError(f"nothing to repeat before {token}")
    try:
        return re.compile("".join(atoms), re.DOTALL)
    except re.error as exc:
        raise ValueError(str(exc)) from exc


def selects(patterns: list[str], tag: str) -> bool:
    """Return whether a filter list selects ``tag``: the last matching pattern decides.

    Args:
        patterns (list[str]): The list, in workflow order.
        tag (str): The tag name.

    Returns:
        bool: True when the list selects the tag.
    """
    selected = False
    for pattern in patterns:
        if compile_glob(pattern.removeprefix("!")).fullmatch(tag):
            selected = not pattern.startswith("!")
    return selected


def _syntax_errors(patterns: list[str]) -> list[str]:
    """Return one error per pattern that is a regular expression or cannot be read.

    Args:
        patterns (list[str]): The filter list.

    Returns:
        list[str]: The errors, empty when every pattern is a filter.
    """
    errors: list[str] = []
    for pattern in patterns:
        if _REGEX_CHARS & set(_ESCAPE.sub("", pattern)):
            errors.append(f"release glob is a regular expression: {pattern}")
            continue
        try:
            compile_glob(pattern.removeprefix("!"))
        except ValueError as exc:
            errors.append(f"release glob {pattern} is invalid: {exc}")
    return errors


def _tags_errors(patterns: list[str], prefix: str, newest: str) -> list[str]:
    """Check a ``tags`` list against the version tool's tag shape.

    Args:
        patterns (list[str]): The filter list.
        prefix (str): ``v`` or an empty string.
        newest (str): The newest release tag of that shape, or an empty string.

    Returns:
        list[str]: The errors.
    """
    errors = _syntax_errors(patterns)
    if errors or not patterns:
        return errors
    sample = f"{prefix}1.2.3"
    other = "1.2.3" if prefix else "v1.2.3"
    shown = ", ".join(patterns)
    for tag in filter(None, (sample, newest)):
        if not selects(patterns, tag):
            errors.append(f"release glob {shown} does not match {tag}")
    if selects(patterns, other):
        errors.append(f"release glob {shown} also matches {other}")
    return errors


def _listed(value: object) -> list[str]:
    """Return a filter value, one string or a list, as a list of strings.

    Args:
        value (object): The YAML value.

    Returns:
        list[str]: The patterns.
    """
    if value is None:
        return []
    return [str(item) for item in value] if isinstance(value, list) else [str(value)]


def push_filters(data: object) -> tuple[list[str], list[str]]:
    """Return ``on.push.tags`` and ``on.push.tags-ignore`` of a parsed workflow.

    Args:
        data (object): The workflow as YAML loads it.

    Returns:
        tuple[list[str], list[str]]: The two lists, empty when the workflow has none.
    """
    if not isinstance(data, dict):
        return [], []
    # YAML 1.1 reads the key "on" as the boolean True.
    events = data.get("on", data.get(True))
    push = events.get("push") if isinstance(events, dict) else None
    if not isinstance(push, dict):
        return [], []
    return _listed(push.get("tags")), _listed(push.get("tags-ignore"))


def workflow_errors(path: Path, prefix: str, newest: str = "") -> list[str]:
    """Return the tag filter errors of one workflow file.

    Args:
        path (Path): The workflow.
        prefix (str): ``v`` or an empty string.
        newest (str): The newest release tag, or an empty string.

    Returns:
        list[str]: The errors.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        return [f"cannot read {path}: {exc}"]
    tags, ignored = push_filters(data)
    if tags and ignored:
        return [f"{path.name}: tags and tags-ignore together; GitHub refuses the workflow"]
    # A workflow may leave release tags to another one with tags-ignore alone.
    return _tags_errors(tags, prefix, newest) + _syntax_errors(ignored)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in ``root`` without raising.

    Args:
        root (Path): The folder.
        *args (str): The git arguments.

    Returns:
        subprocess.CompletedProcess[str]: The finished command.
    """
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )


def prefix_of(root: Path) -> str:
    """Return the tag prefix of the version tool: release-please, else the newest tag.

    Args:
        root (Path): The repository.

    Returns:
        str: ``v`` or an empty string.
    """
    config = root / "release-please-config.json"
    if config.is_file():
        without = re.search(r'"include-v-in-tag"\s*:\s*false', config.read_text(encoding="utf-8"))
        return "" if without else "v"
    if _git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        return ""
    # The newest tag by version, not the first by name (GS-BUG-01).
    return "v" if _tags(root)[:1] and _tags(root)[0].startswith("v") else ""


def _tags(root: Path) -> list[str]:
    """Return the tags of the repository, the newest version first.

    Args:
        root (Path): The repository.

    Returns:
        list[str]: The tags, empty outside a repository.
    """
    return _git(root, "tag", "--list", "--sort=-v:refname").stdout.splitlines()


def newest_release(root: Path, prefix: str) -> str:
    """Return the newest ``X.Y.Z`` tag with ``prefix``, or an empty string.

    A pre-release or another kind of tag is not a release tag, and no filter has to match it.

    Args:
        root (Path): The repository.
        prefix (str): ``v`` or an empty string.

    Returns:
        str: The tag.
    """
    release = re.compile(rf"{prefix}\d+\.\d+\.\d+")
    return next((tag for tag in _tags(root) if release.fullmatch(tag)), "")


def main(argv: list[str] | None = None) -> int:
    """Check every workflow of a repository.

    Args:
        argv (list[str] | None): The arguments, or None for ``sys.argv``.

    Returns:
        int: 0 when every tag filter fits the tag shape, else 1.
    """
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0] if args else ".")
    prefix = prefix_of(root)
    # guardrails-report.yml is checked too: it reports release tags only (GS-BUG-11).
    folder = root / ".github" / "workflows"
    files = sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")])
    newest = newest_release(root, prefix)
    errors = [error for path in files for error in workflow_errors(path, prefix, newest)]
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if errors:
        return 1
    print("tag format check ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
