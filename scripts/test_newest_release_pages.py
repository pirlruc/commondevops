"""The digest can stand on a later page of the release list (CI-029)."""

from __future__ import annotations

import json

import newest_release_digest as n
import pytest
from test_newest_release_digest import IMAGE, A, registry, release, row


def test_the_release_list_is_read_to_its_end(monkeypatch: pytest.MonkeyPatch) -> None:
    """Workflow-only releases can push the last image off the first page."""
    items = [release(f"v2.{number}.0") for number in range(60)]
    items[54] = release("v1.0.0", row("1.0.0", A))

    def api(command: list[str], **_: object) -> str:
        pages = [items[:50], items[50:]]
        return json.dumps(pages if "--paginate" in command else pages[0])

    monkeypatch.setattr(n.subprocess, "check_output", api)
    assert n.newest(IMAGE, "", n.releases("me/x"), registry("1.0.0")) == f"1.0.0@{A}"
