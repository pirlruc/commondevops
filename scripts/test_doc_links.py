"""Tests for markdown fence stripping and link destination extraction."""

from __future__ import annotations

import doc_links_fences as fences
import doc_links_parse as parse
import pytest


def test_strip_fences_blanks_backtick_and_tilde_blocks() -> None:
    """Links inside fenced code blocks are blanked out."""
    raw = "ok [a](b.md)\n```md\n[bad](missing.md)\n```\n~~~md\n[bad2](x.md)\n~~~\nend"
    cleaned = fences.strip_fences(raw)
    assert "[a](b.md)" in cleaned
    assert "missing.md" not in cleaned
    assert "x.md" not in cleaned
    assert cleaned.endswith("end")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", ""),
        ("  <a b.md>  ", "a b.md"),
        ("<unclosed", "<unclosed"),
        ('file.md "title"', "file.md"),
        ("file.md 'title'", "file.md"),
        ("file.md (title)", "file.md"),
        ("plain.md", "plain.md"),
    ],
)
def test_strip_title(raw: str, expected: str) -> None:
    """Optional markdown titles and angle brackets are stripped cleanly."""
    assert fences.strip_title(raw) == expected


def test_iter_destinations_extracts_inline_and_reference_links() -> None:
    """Inline, nested-paren, angle-bracket, and reference links are extracted."""
    text = (
        "[a](a(1).md) [b]( <b%20c.md> ) [bad](unclosed [bad2](<unclosed\n"
        "[ref]: ref.md 't'\n"
        "[empty](   "
    )
    assert parse.iter_destinations(text) == ["a(1).md", "b%20c.md", "ref.md"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("b%20c.md", "b c.md"),
        ("https://example.com", None),
        ("#frag", None),
        ("dir/f.md?q=1#h", "dir/f.md"),
    ],
)
def test_path_from_destination(raw: str, expected: str | None) -> None:
    """External URLs and fragments are skipped; relative paths are unquoted."""
    assert fences.path_from_destination(raw) == expected
