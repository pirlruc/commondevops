"""The restore check runs shell commands against a real SQLite file and a folder."""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
import restore_check

# A stack in a folder: one database, and one folder of uploads.
TOOL = '''import json, os, pathlib, sqlite3, sys
stack = pathlib.Path(os.environ["STACK"]); backup = pathlib.Path(os.environ["BACKUP_DIR"])
def database(folder):
    return sqlite3.connect(folder / "app.db", isolation_level=None)
mode = sys.argv[1]
if mode == "start":
    (stack / "uploads").mkdir(parents=True)
    if stack.name == "source":
        database(stack).executescript("create table people (name text); insert into people values ('a'), ('b');")
        (stack / "uploads" / "photo").write_text("x")
elif mode == "backup":
    (backup / "database.sql").write_text("\\n".join(database(stack).iterdump()))
    (backup / "uploads").mkdir()
    (backup / "uploads" / "photo").write_text("x")
elif mode == "restore":
    database(stack).executescript((backup / "database.sql").read_text())
    (stack / "uploads" / "photo").write_text((backup / "uploads" / "photo").read_text())
elif mode == "counts":
    people = database(stack).execute("select count(*) from people").fetchone()[0]
    print(json.dumps({"database": {"people": people}, "uploads": {"files": len(list((stack / "uploads").iterdir()))}}))
'''
COMMANDS = {
    "backup_list": "echo database; echo uploads",
    "restore_list": "echo uploads database",
    "source": "python3 tool.py start",
    "backup": "python3 tool.py backup",
    "scratch": "python3 tool.py start",
    "restore": "python3 tool.py restore",
    "counts": "python3 tool.py counts",
}


@pytest.fixture(autouse=True)
def stack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write the tool and the manifest, and set every command."""
    monkeypatch.chdir(tmp_path)
    Path("tool.py").write_text(TOOL)
    Path("stores.json").write_text(json.dumps({"stores": {"database": "database.sql", "uploads": "uploads"}}))
    for name, command in COMMANDS.items():
        monkeypatch.setenv(f"{name.upper()}_COMMAND", command)


def test_a_backup_that_restores_passes(capsys: pytest.CaptureFixture[str]) -> None:
    """The empty stack has no table yet, and that is not an error."""
    assert restore_check.main(["--stores", "stores.json"]) == 0
    out = capsys.readouterr().out
    assert "2 stores restore to the same rows" in out
    assert "the counts command failed" not in out


@pytest.mark.parametrize(
    ("name", "command", "message"),
    [
        ("restore_list", "echo database", "the restore does not name uploads"),
        ("backup_list", "echo database", "the backup does not name uploads"),
        ("restore_list", "echo database uploads search", "the restore names search, which is not in the manifest"),
        ("backup", "python3 tool.py backup; rm -r $BACKUP_DIR/uploads", "the backup wrote nothing for uploads at uploads"),
        ("backup", "python3 tool.py backup; : > $BACKUP_DIR/database.sql", "the backup wrote nothing for database"),
        ("backup", "python3 tool.py backup; echo x > $BACKUP_DIR/cache", "the backup wrote cache, which belongs to no store"),
        ("restore", "python3 tool.py restore; rm scratch/uploads/photo", 'uploads had {"files": 1} and has {"files": 0} after the restore'),
        ("restore", "exit 3", "the restore command failed with 3"),
        ("scratch", "cp -r source scratch", "database has rows in the scratch stack before the restore"),
        ("source", "python3 tool.py start; rm source/uploads/photo", "uploads has no row"),
        ("counts", "echo '{\"database\": {\"people\": 1}}'", "the counts command does not name uploads"),
        ("counts", "echo '{\"database\": 1}'", "the counts command did not print"),
        ("counts", "echo rows", "Expecting value"),
        ("scratch", "", "no command for: scratch"),
    ],
)
def test_a_difference_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str, command: str, message: str
) -> None:
    """Each fault has its own message."""
    monkeypatch.setenv(f"{name.upper()}_COMMAND", command)
    assert restore_check.main(["--stores", "stores.json"]) == 1
    assert message in capsys.readouterr().out


@pytest.mark.parametrize("name", ["backup", "counts"])
def test_a_password_in_an_argument_fails(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str) -> None:
    """The process list shows it to every user of the machine."""
    monkeypatch.setattr(restore_check, "PROCESSES", Path("processes"))
    entry = "mkdir -p processes/17; printf '/usr/bin/pg_dump\\0--password=%s' \"$DR_PASSWORD\" > processes/17/cmdline"
    monkeypatch.setenv(f"{name.upper()}_COMMAND", f"{entry}; {COMMANDS[name]}")
    assert restore_check.main(["--stores", "stores.json"]) == 1
    assert "passes the password as an argument of pg_dump" in capsys.readouterr().out


def test_the_process_list_of_this_machine_is_read() -> None:
    """The program waits for its input, so it is there when the list is read."""
    marker = secrets.token_hex(16)
    program = subprocess.Popen([sys.executable, "-c", "input()", marker], stdin=subprocess.PIPE)
    try:
        assert restore_check.exposed(marker, restore_check.PROCESSES) == Path(sys.executable).name
        assert restore_check.exposed(secrets.token_hex(16), restore_check.PROCESSES) == ""
    finally:
        program.communicate(b"\n")


def test_a_password_from_the_file_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only this user can read the file."""
    test = '[ "$(cat "$DR_PASSWORD_FILE")" = "$DR_PASSWORD" ]; [ "$(stat -c %a "$DR_PASSWORD_FILE")" = 600 ]'
    monkeypatch.setenv("BACKUP_COMMAND", f"{test}; {COMMANDS['backup']}")
    assert restore_check.main(["--stores", "stores.json"]) == 0


@pytest.mark.parametrize(
    ("manifest", "message"),
    [
        ({"stores": {}}, "names no store"),
        ({"stores": {"a": "../a"}}, "the path of a is not below the backup folder"),
        ({"stores": {"a": "/a"}}, "the path of a is not below the backup folder"),
        ({"stores": {"a": "x", "b": "x"}}, "have the same path"),
    ],
)
def test_a_manifest_that_proves_nothing_fails(capsys: pytest.CaptureFixture[str], manifest: object, message: str) -> None:
    """No command runs."""
    Path("stores.json").write_text(json.dumps(manifest))
    assert restore_check.main(["--stores", "stores.json"]) == 1
    out = capsys.readouterr().out
    assert message in out
    assert "---" not in out
