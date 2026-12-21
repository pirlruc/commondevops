"""Tests for equal group texts in two reusable workflows (CI-058)."""

from __future__ import annotations

from pathlib import Path

import check_concurrency_groups as ccg
import concurrency_texts as texts_of
from test_check_concurrency_targets import REUSABLE


def test_two_reusable_workflows_need_two_group_texts() -> None:
    """github.workflow is the caller, so equal texts and inputs cancel each other."""
    plain = REUSABLE.format(extra="", group="call-${{ github.workflow }}-${{ github.ref }}-${{ inputs.image }}")
    formatted = REUSABLE.format(
        extra="",
        group="${{ github.event_name == 'x' && format('dispatch-{0}', github.workflow)"
        " || format('call-{0}-{1}', github.workflow, github.ref) }}",
    )
    texts = {"a.yml": plain, "b.yml": formatted, "caller.yml": "on:\n  push:\nconcurrency:\n  group: call\n"}
    assert texts_of.shared_groups(texts) == [
        "a.yml, b.yml: one group text 'call', so a caller of both has one cancelled"
    ]
    texts["b.yml"] = formatted.replace("call-", "call-scan-")
    assert texts_of.shared_groups(texts) == []


def test_a_folder_with_a_shared_group_fails(tmp_path: Path) -> None:
    """The check over a folder compares its files."""
    text = REUSABLE.format(extra="", group="call-${{ github.workflow }}-${{ github.ref }}")
    (tmp_path / "a.yml").write_text(text, encoding="utf-8")
    assert ccg.main(["x", str(tmp_path)]) == 0
    (tmp_path / "b.yml").write_text(text, encoding="utf-8")
    assert ccg.main(["x", str(tmp_path)]) == 1
