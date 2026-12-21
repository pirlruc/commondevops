"""The round trip runs shell migrations against a real SQLite file and a real git."""

from __future__ import annotations

import subprocess
from pathlib import Path

import migration_roundtrip as mr
import pytest

# A small migration tool. Each folder below m/ is one revision with up.sql and down.sql.
TOOL = '''import glob, json, os, pathlib, sqlite3, sys
db = sqlite3.connect(os.environ["DB"], isolation_level=None)
db.execute("create table if not exists version (id text)")
done = [row[0] for row in db.execute("select id from version order by id")]
mode = sys.argv[1]
if mode == "up":
    for folder in sorted(glob.glob("m/*")):
        if (name := os.path.basename(folder)) not in done:
            db.executescript(pathlib.Path(folder, "up.sql").read_text())
            db.execute("insert into version values (?)", (name,))
elif mode == "down":
    for name in [item for item in reversed(done) if item > os.environ["TARGET_REVISION"]]:
        db.executescript(pathlib.Path("m", name, "down.sql").read_text())
        db.execute("delete from version where id = ?", (name,))
elif mode == "revision":
    print(done[-1] if done else "")
else:
    names = [row[0] for row in db.execute("select name from sqlite_master where type='table' and name <> 'version'")]
    print(json.dumps({name: db.execute(f"select count(*) from {name}").fetchone()[0] for name in names}))
'''
FIRST = ("create table users (id int, name text);", "drop table users;")
SECOND = ("alter table users add column mail text;", "alter table users drop column mail;")


def git(root: Path, *args: str) -> None:
    """Run git with an identity."""
    who = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false")
    subprocess.run(["git", *who, *args], cwd=root, check=True, capture_output=True)


def revision(root: Path, name: str, sql: tuple[str, str]) -> None:
    """Commit one migration."""
    folder = root / "m" / name
    folder.mkdir(parents=True)
    (folder / "up.sql").write_text(sql[0])
    (folder / "down.sql").write_text(sql[1])
    git(root, "add", "-A")
    git(root, "commit", "-qm", name)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with one released migration."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    (root / "tool.py").write_text(TOOL)
    revision(root, "1", FIRST)
    git(root, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    monkeypatch.setenv("DB", str(tmp_path / "test.db"))
    for name, mode in (("UPGRADE", "up"), ("DOWNGRADE", "down"), ("COUNTS", "counts"), ("REVISION", "revision")):
        monkeypatch.setenv(f"{name}_COMMAND", f"python3 tool.py {mode}")
    monkeypatch.setenv("SEED_COMMAND", """python3 -c "import os, sqlite3
db = sqlite3.connect(os.environ['DB'])
db.executemany('insert into users (id, name) values (?, ?)', [(1, 'a'), (2, 'b')])
db.commit()" """)
    return root


def check(repo: Path, changed: str = "") -> int:
    """Run the round trip."""
    return mr.main(["--root", str(repo), "--changed-tables", changed])


def test_a_good_migration_keeps_its_rows(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The database starts at the schema of the last release."""
    revision(repo, "2", SECOND)
    assert check(repo) == 0
    out = capsys.readouterr().out
    assert "last release: v1.0.0" in out
    assert "1 tables kept their rows, and the migrations after '1' replay" in out
    listed = subprocess.run(["git", "worktree", "list"], cwd=repo, capture_output=True, text=True, check=True).stdout
    assert len(listed.splitlines()) == 1


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        (("delete from users where id = 1;", "select 1;"), "after the upgrade: users had 2 rows and has 1"),
        (("alter table users rename to people;", "alter table people rename to users;"), "users had 2 rows and has no table"),
        (("select 1;", "delete from users;"), "after the replay: users had 2 rows and has 0"),
        (("alter table users add column mail text;", "select 1;"), "the upgrade command failed"),
        (("select 1;", "no sql;"), "the downgrade command failed"),
    ],
)
def test_a_bad_migration_fails(repo: Path, capsys: pytest.CaptureFixture[str], sql: tuple[str, str], message: str) -> None:
    """Each one passes a test that only creates the newest schema."""
    revision(repo, "2", sql)
    assert check(repo) == 1
    assert message in capsys.readouterr().out


def test_a_named_table_may_change(repo: Path) -> None:
    """The caller lists it."""
    revision(repo, "2", ("delete from users where id = 1;", "select 1;"))
    assert check(repo, "users") == 0


def test_without_a_new_migration_nothing_replays(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The result says so."""
    (repo / "README").write_text("x")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "docs")
    assert check(repo) == 0
    assert "no new migration since revision '1'" in capsys.readouterr().out


def test_without_a_release_the_database_starts_empty(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The tag on this commit does not count: it is the release under test."""
    assert check(repo) == 0
    out = capsys.readouterr().out
    assert "last release: none" in out
    assert "every migration ran up, down, and up" in out


@pytest.mark.parametrize(
    ("name", "command", "message"),
    [
        ("SEED", "true", "the seed wrote no row"),
        ("COUNTS", "echo none", "did not print JSON"),
        ("COUNTS", "echo '[1]'", "did not print an object"),
        ("COUNTS", "echo '{\"users\": \"2\"}'", "did not print an object"),
        ("DOWNGRADE", "true", "the downgrade stopped at '2' and not at '1'"),
        ("REVISION", "echo $RANDOM$RANDOM", "the downgrade stopped at"),
        ("SEED", " ", "no command for: seed"),
    ],
)
def test_a_command_that_proves_nothing_fails(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, name: str, command: str, message: str
) -> None:
    """An empty database cannot lose a row (CI-035)."""
    revision(repo, "2", SECOND)
    monkeypatch.setenv(f"{name}_COMMAND", command)
    assert check(repo) == 1
    assert message in capsys.readouterr().out


def test_the_second_upgrade_reaches_the_same_revision(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An upgrade that stops early the second time is found."""
    revision(repo, "2", SECOND)
    flag = tmp_path / "ran"
    monkeypatch.setenv("DOWNGRADE_COMMAND", f"touch {flag}; python3 tool.py down")
    monkeypatch.setenv("UPGRADE_COMMAND", f"[ -e {flag} ] || python3 tool.py up")
    assert check(repo) == 1
