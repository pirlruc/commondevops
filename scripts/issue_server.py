"""Test helper: a stand-in for the GitHub issue list and the clock.

Each lookup returns the next list of titles, and the last list repeats. A pause
moves the clock at once.
"""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import check_done_open as cdo
import pytest

MANIFEST = """
phases:
  - id: A-001
    status: done
    tasks:
      - {id: A-001-T1, status: done}
      - {id: A-001-T2, status: open}
"""


class GitHub:
    """Serve one answer per lookup, and move the clock on a pause."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *answers: list[str]) -> None:
        """Install the stand-ins for gh, the clock, and the pause."""
        self.answers = list(answers)
        self.now = 0.0
        self.lookups = 0
        monkeypatch.setattr(subprocess, "run", self.run)
        monkeypatch.setattr(cdo.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(cdo, "pause", self.advance)
        monkeypatch.setenv("GH_TOKEN", "t")
        monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")

    def advance(self, seconds: float) -> None:
        """Advance the clock."""
        self.now += seconds

    def run(self, *_: object, **__: object) -> SimpleNamespace:
        """Return the next answer. The last one repeats."""
        self.lookups += 1
        titles = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        issues = [{"title": title} for title in titles]
        return SimpleNamespace(returncode=0, stdout=json.dumps(issues), stderr="")
