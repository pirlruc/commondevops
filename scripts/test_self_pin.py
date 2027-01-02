"""A pin of this repository's own action names a release (CMN-BUG-07)."""

from __future__ import annotations

import re

from release_steps import WORKFLOWS


def test_every_self_pin_names_a_release_tag() -> None:
    """A commit without a tag can be lost, and the nested pin check refuses it."""
    lines = [
        line
        for path in WORKFLOWS.glob("*.yml")
        for line in path.read_text().splitlines()
        if "uses: pirlruc/commondevops/.github/actions/" in line and not line.lstrip().startswith("#")
    ]
    assert len(lines) == 3
    assert [line for line in lines if not re.search(r"@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line)] == []
