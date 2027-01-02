# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Keep checked acceptance and verification boxes across an --update rewrite."""

from __future__ import annotations

import re

_BOX = re.compile(r"^(?P<prefix>- \[)(?P<mark>[ xX])(\] )(?P<text>.+)$", re.MULTILINE)
_HEADING = re.compile(r"^#{1,6} (?P<title>.+)$", re.MULTILINE)


def _normal(text: str) -> str:
    """Fold case, collapse whitespace and drop a trailing period.

    Args:
        text (str): The text of one checkbox or heading.

    Returns:
        str: The text used to match it across a rewrite.
    """
    return " ".join(text.split()).casefold().rstrip(".")


def _section_of(body: str, offset: int) -> str:
    """Return the normalized heading that precedes ``offset``, or an empty string.

    Args:
        body (str): The issue body.
        offset (int): Where the checkbox starts.

    Returns:
        str: The heading of the checkbox's section.
    """
    title = ""
    for match in _HEADING.finditer(body, 0, offset):
        title = match.group("title")
    return _normal(title)


def _key(body: str, match: re.Match[str]) -> tuple[str, str]:
    """Return the section and text that identify one checkbox.

    Args:
        body (str): The issue body.
        match (re.Match[str]): The checkbox line.

    Returns:
        tuple[str, str]: Its section heading and its text, both normalized.
    """
    return _section_of(body, match.start()), _normal(match.group("text"))


def _checked(existing: str) -> tuple[set[tuple[str, str]], set[str]]:
    """Return the checked boxes of ``existing`` by section, and by text when the text is unique.

    Args:
        existing (str): The body on GitHub.

    Returns:
        tuple[set[tuple[str, str]], set[str]]: Checked (section, text) keys, and the
            checked texts that occur only once in the body.
    """
    keys = [(_key(existing, match), match.group("mark")) for match in _BOX.finditer(existing)]
    counts: dict[str, int] = {}
    for (_, text), _ in keys:
        counts[text] = counts.get(text, 0) + 1
    done = {key for key, mark in keys if mark.lower() == "x"}
    unique = {text for _, text in done if counts[text] == 1}
    return done, unique


def preserve_checks(rendered: str, existing: str | None) -> str:
    """Copy ``[x]`` marks from ``existing`` onto matching lines in ``rendered``.

    A box matches by its normalized text, so a case or spacing edit keeps the mark.
    When the old body holds that text more than once, the section heading decides,
    so the same text under two headings stays separate (GS-IMP-01).

    Args:
        rendered (str): The body written from the manifest.
        existing (str | None): The body on GitHub, if any.

    Returns:
        str: ``rendered`` with the checked boxes of ``existing`` kept.
    """
    if not existing:
        return rendered
    done, unique = _checked(existing)
    if not done:
        return rendered

    def _keep(match: re.Match[str]) -> str:
        key = _key(rendered, match)
        mark = "x" if key in done or key[1] in unique else match.group("mark")
        return f"{match.group('prefix')}{mark}] {match.group('text')}"

    return _BOX.sub(_keep, rendered)
