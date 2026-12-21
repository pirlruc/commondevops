"""Configuration files parse, have no repeated key, and match their schema."""

from __future__ import annotations

import json
from pathlib import Path

import config_lint as cl
import pytest

GOOD = {
    "a.yaml": "x: 1\n---\nsecret: !vault |\n  abc\nlist: !reference [a, b]\nmap: !Sub {k: v}\n",
    "b.yml": "base: &b {k: 1}\nother:\n  <<: *b\n  k: 2\n",
    "c.json": '{"port": 80}',
    "d.toml": "port = 80\n",
    "port.schema.json": json.dumps({"type": "object", "required": ["port"], "properties": {"port": {"type": "integer"}}}),
}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """One good file of each type."""
    for name, text in GOOD.items():
        (tmp_path / name).write_text(text)
    return tmp_path


def check(root: Path, files: str = "", schemas: str = "") -> int:
    """Run the lint."""
    return cl.main(["--root", str(root), "--files", files, "--schemas", schemas])


def test_good_files_pass(root: Path) -> None:
    """Tags of other tools, merge keys, and several documents are fine."""
    assert check(root, "*.yaml\n*.yml\n*.json\n*.toml", "c.json=port.schema.json\nd.toml=port.schema.json") == 0


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("x.yaml", "a: 1\na: 2\n", "repeated key a"),
        ("x.yaml", "t: !tag\n  a: 1\n  a: 2\n", "line 3: repeated key a"),
        ("x.yaml", "a: [1\n", "x.yaml"),
        ("x.json", '{"a": 1, "a": 2}', "repeated key a"),
        ("x.json", "{", "Expecting"),
        ("x.toml", "a = 1\na = 2\n", "x.toml"),
        ("x.ini", "[a]", ".ini is not one of"),
        ("x", "[a]", "no extension is not one of"),
    ],
)
def test_a_broken_file_is_named(root: Path, capsys: pytest.CaptureFixture[str], name: str, text: str, message: str) -> None:
    """The message stays on one line, so GitHub shows all of it."""
    (root / name).write_text(text)
    assert check(root, name) == 1
    out = capsys.readouterr().out
    assert message in out
    assert f"::error::{name}: " in out


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("a.yaml=port.schema.json", "a.yaml: $: 'port' is a required property"),
        ("gone/*.json=port.schema.json", "matches no file"),
        ("c.json", "is not glob=schema"),
        ("c.json=gone.json", "No such file"),
        ("c.json=bad.schema.json", "bad.schema.json is not a valid schema"),
    ],
)
def test_a_schema_line_that_fails(root: Path, capsys: pytest.CaptureFixture[str], line: str, message: str) -> None:
    """A wrong line is not skipped."""
    (root / "bad.schema.json").write_text('{"type": "nothing"}')
    assert check(root, "c.json", line) == 1
    assert message in capsys.readouterr().out


def test_no_file_is_not_a_pass(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Neither without input nor with a typo (CI-035)."""
    assert check(root) == 1
    assert check(root, "confg/*.yaml") == 1
    assert "confg/*.yaml matches no file" in capsys.readouterr().out
