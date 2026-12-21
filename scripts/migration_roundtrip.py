#!/usr/bin/env python3
"""Upgrade a database with rows, then replay the new migrations (APP-SQL-001).

The commands come from the caller, so no migration tool is assumed. They run with
bash in the source tree whose migrations they apply:

1. In the tree of the last release: upgrade, seed, count the rows.
2. In the current tree: upgrade, count again, compare.
3. In the current tree: downgrade to the revision of step 1, upgrade, compare.

``CURRENT_TREE`` has the path of the current tree in every command, and
``TARGET_REVISION`` has the revision for the downgrade.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

COMMANDS = ("upgrade", "downgrade", "seed", "counts", "revision")


class RoundtripError(Exception):
    """The round trip found a problem."""


@dataclass
class Commands:
    """Runs the commands of the caller."""

    text: dict[str, str]
    current: Path

    def run(self, name: str, tree: Path, target: str = "") -> str:
        """Run one command and return its output.

        Raises:
            RoundtripError: The command failed.
        """
        print(f"--- {name} in {'the current tree' if tree == self.current else 'the last release'}", flush=True)
        env = {**os.environ, "CURRENT_TREE": str(self.current), "TARGET_REVISION": target}
        command = ["bash", "-euo", "pipefail", "-c", self.text[name]]
        done = subprocess.run(command, cwd=tree, env=env, stdout=subprocess.PIPE, text=True, check=False)
        print(done.stdout, end="", flush=True)
        if done.returncode:
            raise RoundtripError(f"the {name} command failed with {done.returncode}")
        return done.stdout.strip()

    def counts(self, tree: Path) -> dict[str, int]:
        """Return the rows of each table.

        Raises:
            RoundtripError: The output is not an object of numbers.
        """
        text = self.run("counts", tree)
        try:
            found = json.loads(text)
        except json.JSONDecodeError as error:
            raise RoundtripError(f"the counts command did not print JSON: {error}") from error
        if not isinstance(found, dict) or not all(isinstance(rows, int) for rows in found.values()):
            raise RoundtripError("the counts command did not print an object of table and number")
        return found


def last_release(root: Path) -> str:
    """Return the newest tag before this commit, or an empty string."""
    command = ["git", "describe", "--tags", "--abbrev=0", "HEAD^"]
    return subprocess.run(command, cwd=root, capture_output=True, text=True, check=False).stdout.strip()


def compare(before: dict[str, int], after: dict[str, int], changed: set[str], when: str) -> None:
    """Fail when a table has another number of rows.

    Args:
        before: Rows by table.
        after: Rows by table.
        changed: Tables that a migration changes on purpose.
        when: Step to name in the message.

    Raises:
        RoundtripError: A table lost, gained, or is missing.
    """
    wrong = [
        f"{table} had {rows} rows and has {after.get(table, 'no table')}"
        for table, rows in before.items()
        if table not in changed and after.get(table) != rows
    ]
    if wrong:
        raise RoundtripError(f"{when}: {'; '.join(wrong)}")


def start(commands: Commands, base: Path | None) -> tuple[str, dict[str, int]]:
    """Create the database of the last release with rows, and upgrade it.

    Args:
        commands: Commands of the caller.
        base: Tree of the last release, or None when there is no release.

    Returns:
        The revision before the upgrade, and the rows to keep.

    Raises:
        RoundtripError: The seed wrote nothing.
    """
    first = base or commands.current
    commands.run("upgrade", first)
    revision = commands.run("revision", first) if base else ""
    commands.run("seed", first)
    rows = commands.counts(first)
    if not any(rows.values()):
        raise RoundtripError("the seed wrote no row, so an upgrade cannot lose one")
    if base:
        commands.run("upgrade", commands.current)
    return revision, rows


def replay(commands: Commands, revision: str, head: str) -> None:
    """Run the new migrations down and up again.

    Raises:
        RoundtripError: The database is not at the expected revision.
    """
    commands.run("downgrade", commands.current, revision)
    found = commands.run("revision", commands.current)
    if found != revision:
        raise RoundtripError(f"the downgrade stopped at '{found}' and not at '{revision}'")
    commands.run("upgrade", commands.current)
    found = commands.run("revision", commands.current)
    if found != head:
        raise RoundtripError(f"the second upgrade stopped at '{found}' and not at '{head}'")


def roundtrip(commands: Commands, base: Path | None, changed: set[str]) -> str:
    """Run the three steps and return what was checked.

    Args:
        commands: Commands of the caller.
        base: Tree of the last release, or None.
        changed: Tables that a migration changes on purpose.
    """
    revision, rows = start(commands, base)
    head = commands.run("revision", commands.current)
    if head == revision:
        return f"no new migration since revision '{revision}'"
    if base:
        compare(rows, commands.counts(commands.current), changed, "after the upgrade")
    replay(commands, revision, head)
    if base:
        compare(rows, commands.counts(commands.current), changed, "after the replay")
        return f"{len(rows)} tables kept their rows, and the migrations after '{revision}' replay"
    commands.counts(commands.current)
    return "no release tag: every migration ran up, down, and up from an empty database"


def run_from_release(commands: Commands, tag: str, changed: set[str]) -> str:
    """Check out the last release beside the current tree and run the round trip.

    Args:
        commands: Commands of the caller.
        tag: Tag of the last release, or empty.
        changed: Tables that a migration changes on purpose.
    """
    if not tag:
        return roundtrip(commands, None, changed)
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder) / "release"
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(base), tag], cwd=commands.current, check=True)
        try:
            return roundtrip(commands, base, changed)
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(base)], cwd=commands.current, check=True)


def main(argv: list[str]) -> int:
    """Read the commands and report the result."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--changed-tables", default="", help="Space-separated")
    options = parser.parse_args(argv)
    root = options.root.resolve()
    text = {name: os.environ.get(f"{name.upper()}_COMMAND", "").strip() for name in COMMANDS}
    missing = [name for name, command in text.items() if not command]
    if missing:
        print(f"::error::no command for: {', '.join(missing)}")
        return 1
    tag = last_release(root)
    print(f"last release: {tag or 'none, so the database starts empty'}")
    try:
        print(run_from_release(Commands(text, root), tag, set(options.changed_tables.split())))
    except RoundtripError as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
