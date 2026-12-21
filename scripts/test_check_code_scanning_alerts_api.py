"""Tests for the code-scanning API reads (CI-035)."""

from __future__ import annotations

import json

import check_code_scanning_alerts as csa
import pytest

SHA = "a" * 40


def test_waits_until_two_reads_agree(monkeypatch: pytest.MonkeyPatch) -> None:
    """A category that arrives late is still compared."""
    reads = iter([["a"], ["a", "b"], ["a", "b"]])
    monkeypatch.setattr(
        csa, "fetch", lambda *_: [{"category": c, "commit_sha": SHA} for c in next(reads)]
    )
    assert csa.wait_for_analyses("o/r", "ref", SHA, 5, 0) == {"a", "b"}


def test_fetch_joins_the_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """gh --slurp returns a list of pages."""
    seen: list[list[str]] = []

    def output(command: list[str], **_: object) -> str:
        seen.append(command)
        return json.dumps([[{"number": 1}], [{"number": 2}]])

    monkeypatch.setattr(csa.subprocess, "check_output", output)
    assert [item["number"] for item in csa.fetch("o/r", "alerts?state=open")] == [1, 2]
    assert seen[0][-1] == "repos/o/r/code-scanning/alerts?state=open&per_page=100"
