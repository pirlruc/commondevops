#!/usr/bin/env python3
"""Back up a seeded stack, restore it into an empty one, and compare (INFRA-DR-005, INFRA-DR-008).

The commands come from the caller and run with bash, so no database is assumed:

1. ``backup_list`` and ``restore_list`` print the stores of each script, one per line.
   Both have to be equal to the manifest.
2. ``source`` starts a stack with rows, and ``backup`` writes to ``BACKUP_DIR``. Each
   store has to be there, and nothing else.
3. ``scratch`` starts an empty stack, and ``restore`` reads ``BACKUP_DIR``. ``counts``
   has to print the same rows as before. ``STACK`` is ``source`` or ``scratch``.

``DR_PASSWORD`` and the file ``DR_PASSWORD_FILE`` have a password for this run only. A
process that has it in its arguments fails the check (INFRA-DR-009). The process list
is read many times a second, so a very short process can be missed.
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from backup_stores import Counts, compare, difference, read_counts, read_stores, written

COMMANDS = ("backup_list", "restore_list", "source", "backup", "scratch", "restore", "counts")
PROCESSES = Path("/proc")
INTERVAL = 0.02


class RestoreError(Exception):
    """The backup does not restore."""


def exposed(secret: str, processes: Path) -> str:
    """Return the program that has a secret in its arguments, or an empty text."""
    for path in processes.glob("[0-9]*/cmdline"):
        try:
            words = path.read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue  # The process ended.
        if any(secret in word for word in words):
            return Path(words[0]).name
    return ""


@dataclass
class Stack:
    """Runs the commands of the caller."""

    text: dict[str, str]
    folder: Path
    password: str = field(default_factory=lambda: secrets.token_hex(16))
    leaks: set[str] = field(default_factory=set)

    @contextmanager
    def watched(self) -> Iterator[None]:
        """Look for the password in the process list until the block ends."""
        done = threading.Event()

        def look() -> None:
            ended = False
            while not ended:
                ended = done.wait(INTERVAL)  # The last look is after the command.
                if program := exposed(self.password, PROCESSES):
                    self.leaks.add(program)

        thread = threading.Thread(target=look, daemon=True)
        thread.start()
        try:
            yield
        finally:
            done.set()
            thread.join()

    def run(self, name: str, stack: str = "source") -> str:
        """Run one command and return its output.

        Raises:
            RestoreError: The command failed, or showed the password in the process list.
        """
        print(f"--- {name} ({stack})", flush=True)
        backup, password = self.folder / "backup", self.folder / "password"
        env = {"BACKUP_DIR": str(backup), "STACK": stack, "DR_PASSWORD": self.password, "DR_PASSWORD_FILE": str(password)}
        command = ["bash", "-euo", "pipefail", "-c", self.text[name]]
        # A stack that stays in the background keeps the output open, so it goes to a file.
        with self.watched(), (self.folder / "output").open("w+", encoding="utf-8") as output:
            done = subprocess.run(command, env={**os.environ, **env}, stdout=output, check=False)
            output.seek(0)
            text = output.read()
        print(text, end="", flush=True)
        if self.leaks:
            raise RestoreError(f"{name} passes the password as an argument of {', '.join(sorted(self.leaks))} (INFRA-DR-009)")
        if done.returncode:
            raise RestoreError(f"the {name} command failed with {done.returncode}")
        return text

    def counts(self, stack: str) -> Counts:
        """Return the rows of each store."""
        return read_counts(self.run("counts", stack))

    def rows_before_restore(self) -> Counts:
        """Return the rows of the empty stack. Without tables the command may fail."""
        try:
            return self.counts("scratch")
        except (RestoreError, ValueError):
            if self.leaks:
                raise
            return {}


def raise_first(problems: list[str]) -> None:
    """Raise when there is a problem.

    Raises:
        RestoreError: All problems.
    """
    if found := [problem for problem in problems if problem]:
        raise RestoreError("; ".join(found))


def seeded(stack: Stack, stores: dict[str, str]) -> Counts:
    """Start the source and return its rows.

    Raises:
        RestoreError: A store has no row, or the counts name other stores than the manifest.
    """
    stack.run("source")
    rows = stack.counts("source")
    raise_first([difference("counts command", set(rows), set(stores))])
    raise_first([f"{name} has no row, so a lost store would not be seen" for name, tables in rows.items() if not any(tables.values())])
    return rows


def check(stack: Stack, stores: dict[str, str]) -> str:
    """Run every step and return what was proven.

    Args:
        stack: Commands of the caller.
        stores: Path of each store below the backup folder.
    """
    names = {side: set(stack.run(f"{side}_list").split()) for side in ("backup", "restore")}
    raise_first([difference(side, listed, set(stores)) for side, listed in names.items()])
    rows = seeded(stack, stores)
    stack.run("backup")
    raise_first(written(stack.folder / "backup", stores))
    stack.run("scratch", "scratch")
    early = stack.rows_before_restore()
    raise_first([f"{name} has rows in the scratch stack before the restore" for name, tables in early.items() if any(tables.values())])
    stack.run("restore", "scratch")
    raise_first(compare(rows, stack.counts("scratch")))
    return f"{len(stores)} stores restore to the same rows"


def main(argv: list[str]) -> int:
    """Read the commands and report the result."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stores", type=Path, required=True)
    options = parser.parse_args(argv)
    text = {name: os.environ.get(f"{name.upper()}_COMMAND", "").strip() for name in COMMANDS}
    if missing := [name for name, command in text.items() if not command]:
        print(f"::error::no command for: {', '.join(missing)}")
        return 1
    with tempfile.TemporaryDirectory() as name:
        stack = Stack(text, Path(name))
        (stack.folder / "backup").mkdir()
        password = stack.folder / "password"
        password.touch(mode=0o600)
        password.write_text(stack.password, encoding="utf-8")
        print(f"::add-mask::{stack.password}", flush=True)
        try:
            print(check(stack, read_stores(options.stores)))
        except (RestoreError, OSError, ValueError) as error:
            print(f"::error::{error}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
