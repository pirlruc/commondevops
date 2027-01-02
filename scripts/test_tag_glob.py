# Vendored from github-scaffold 1.25.4 tests/test_tag_glob.py, without the shell entry point.
"""GS-TAGFMT-001: the release tag filter is read as GitHub reads it, from parsed YAML."""

from __future__ import annotations

import hashlib
import io
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import tag_glob

# sha256 of scripts/tag_glob.py of the named scaffold release.
SOURCE = "437e5d0f52a90980e448b28bf0ebba9e52fb1f77da562c36c3d1b4ecdf7c9b53"
ROOT = Path(__file__).resolve().parents[1]


def write(path: Path, text: str) -> Path:
    """Write a fixture file and its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_the_copy_equals_its_source() -> None:
    """One added header line, and nothing else. The scaffold checkout is absent in CI."""
    lines = (ROOT / "scripts" / "tag_glob.py").read_bytes().splitlines(keepends=True)
    assert lines[1].startswith(b"# Vendored from pirlruc/github-scaffold@1.25.4 (")
    assert hashlib.sha256(b"".join([lines[0], *lines[2:]])).hexdigest() == SOURCE


def run(root: Path) -> subprocess.CompletedProcess[str]:
    """Run the module in this process, so coverage sees it.

    Args:
        root (Path): The fixture repository.

    Returns:
        subprocess.CompletedProcess[str]: The status and what was printed.
    """
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = tag_glob.main([str(root)])
    return subprocess.CompletedProcess([], code, out.getvalue(), err.getvalue())


def check(root: Path, tags: str, v_tag: bool = True) -> subprocess.CompletedProcess[str]:
    """Run the check on a repository whose push trigger holds ``tags``.

    Args:
        root (Path): The fixture repository.
        tags (str): The lines under ``push:``, indented by four spaces.
        v_tag (bool): Whether the version tool writes ``v1.2.3``.

    Returns:
        subprocess.CompletedProcess[str]: The finished check.
    """
    flag = "true" if v_tag else "false"
    write(root / "release-please-config.json", f'{{ "include-v-in-tag": {flag} }}\n')
    write(root / ".github/workflows/release.yml", f"on:\n  push:\n{tags}jobs: {{}}\n")
    return run(root)


@pytest.mark.parametrize(
    "tags",
    [
        '    tags:\n      - "v[0-9]+.[0-9]+.[0-9]+"\n',
        '    tags:\n      - "v[0-9]*.[0-9]*.[0-9]*"  # release tags\n',
        '    tags: ["v[0-9]*", "v0.0.0-*"]\n',
        '    tags: ["v[0-9]*"]  # inline, with a comment\n',
        '    tags:\n      # a comment line\n      - "v[0-9]*"\n\n      - "v0.0.0-*"\n',
        '    tags: ["v**", "!v*-rc*"]\n',
        '    tags: ["*", "!*.*.*", "v*"]\n',
        "    tags: v[0-9]*\n",
        '    tags-ignore: ["*-rc*"]\n',
    ],
)
def test_a_release_filter_passes(tmp_path: Path, tags: str) -> None:
    done = check(tmp_path, tags)
    assert done.returncode == 0, done.stderr
    assert "tag format check ok" in done.stdout


@pytest.mark.parametrize(
    ("tags", "message"),
    [
        ('    tags: ["^v\\\\d+"]\n', "regular expression"),
        ('    tags: ["v(1|2).*"]\n', "regular expression"),
        ('    tags: ["v[0-9]{1}"]\n', "regular expression"),
        ('    tags: ["v?1.2.3"]\n', "also matches 1.2.3"),
        ('    tags: ["v*", "!v1.*"]\n', "does not match v1.2.3"),
        ('    tags: ["*"]\n', "also matches 1.2.3"),
        ('    tags: ["v[0-9]*", "1.*"]\n', "also matches 1.2.3"),
        ('    tags: ["!v*"]\n', "does not match v1.2.3"),
        ('    tags: ["+v*"]\n', "nothing to repeat"),
        ('    tags: ["v[9-0]"]\n', "invalid"),
        ('    tags: ["v[0-9"]\n', "has no ]"),
        ('    tags-ignore: ["v*"]  # kept\n    tags: ["v*"]\n', "tags and tags-ignore together"),
        ('    tags-ignore: ["^v"]\n', "regular expression"),
        ("    tags: [v*\n", "cannot read"),
    ],
)
def test_a_wrong_filter_fails_with_its_reason(tmp_path: Path, tags: str, message: str) -> None:
    done = check(tmp_path, tags)
    assert done.returncode == 1, done.stdout
    assert message in done.stderr
    assert "Traceback" not in done.stderr


def test_a_tags_ignore_alone_does_not_have_to_name_the_release(tmp_path: Path) -> None:
    """A CI workflow may leave release tags to another workflow."""
    done = check(tmp_path, '    tags-ignore: ["v*"]\n')
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("trigger", ["on: push\n", "on: [push]\n", "on:\n  push:\n"])
def test_a_workflow_without_a_tag_filter_passes(tmp_path: Path, trigger: str) -> None:
    write(tmp_path / ".github/workflows/ci.yaml", f"{trigger}jobs: {{}}\n")
    done = run(tmp_path)
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize(
    ("pattern", "tag", "matches"),
    [
        ("v*", "v1/2", False),
        ("v**", "v1/2", True),
        ("v*", "v", True),
        ("ab?c", "ac", True),
        ("ab?c", "abc", True),
        ("ab?c", "abbc", False),
        ("ab+c", "abbbc", True),
        ("ab+c", "ac", False),
        ("v[0-9]+", "v12", True),
        ("v[a-z0]", "v0", True),
        ("v[a-z0]", "v1", False),
        ("v1.2", "v1x2", False),
    ],
)
def test_the_filter_syntax_follows_github(pattern: str, tag: str, matches: bool) -> None:
    assert bool(tag_glob.compile_glob(pattern).fullmatch(tag)) is matches


def test_the_prefix_comes_from_the_newest_tag_and_main_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In process, so coverage sees the module."""

    def git(*args: str) -> None:
        base = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@e"]
        subprocess.run([*base, *args], check=True, capture_output=True)

    write(tmp_path / ".github/workflows/r.yml", 'on:\n  push:\n    tags: ["[0-9]*"]\n')
    assert tag_glob.main([str(tmp_path)]) == 0
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "t")
    git("tag", "0.1.0")
    git("tag", "v1.0.0")
    assert tag_glob.main([str(tmp_path)]) == 1
    assert "does not match v1.2.3" in capsys.readouterr().err
    assert tag_glob.main([str(tmp_path / "absent")]) == 0


def repository(root: Path, *tags: str) -> None:
    """Create a repository with ``tags`` on one commit."""

    def git(*args: str) -> None:
        base = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@e"]
        subprocess.run([*base, *args], check=True, capture_output=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "t")
    for tag in tags:
        git("tag", tag)


def test_the_filter_matches_the_newest_release_tag(tmp_path: Path) -> None:
    """GS-W10-02: one digit per part matches 1.2.3 and not 1.24.0 (REL-VER-004)."""
    repository(tmp_path, "1.2.0", "1.24.0", "1.25.0-rc1", "nightly-2")
    workflow = write(
        tmp_path / ".github/workflows/r.yml",
        'on:\n  push:\n    tags: ["[0-1].[0-9].[0-9]"]\n',
    )
    done = run(tmp_path)
    assert done.returncode == 1, done.stdout
    assert "does not match 1.24.0" in done.stderr
    write(workflow, 'on:\n  push:\n    tags: ["[0-9]+.[0-9]+.[0-9]+"]\n')
    assert run(tmp_path).returncode == 0


@pytest.mark.parametrize(
    ("pattern", "tag", "matches"),
    [
        ("v\\+*", "v+1", True),
        ("v\\+*", "vv1", False),
        ("a\\*", "a*", True),
        ("a\\*", "ab", False),
        ("v[\\]0]", "v]", True),
        ("v\\(1\\)", "v(1)", True),
    ],
)
def test_a_backslash_makes_a_literal(pattern: str, tag: str, matches: bool) -> None:
    r"""GS-W10-07: GitHub reads ``\x`` as x."""
    assert bool(tag_glob.compile_glob(pattern).fullmatch(tag)) is matches


def test_an_escaped_character_is_not_a_regular_expression(tmp_path: Path) -> None:
    done = check(tmp_path, '    tags: ["v[0-9]*", "!v*\\\\+*"]\n')
    assert done.returncode == 0, done.stderr


def test_a_lone_backslash_is_refused() -> None:
    with pytest.raises(ValueError, match="escapes nothing"):
        tag_glob.compile_glob("v\\")


def test_only_top_level_workflows_are_read(tmp_path: Path) -> None:
    """GS-W10-07: GitHub runs no workflow from a sub-folder."""
    write(tmp_path / ".github/workflows/old/r.yml", 'on:\n  push:\n    tags: ["^v"]\n')
    done = run(tmp_path)
    assert done.returncode == 0, done.stderr
