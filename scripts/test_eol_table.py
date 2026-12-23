"""The request for the end-of-life table is tried again, and an unknown product is an error."""

from __future__ import annotations

import subprocess
from types import SimpleNamespace
from typing import Any

import eol_table
import pytest


class Service:
    """Stands in for curl, and gives one answer per request."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *answers: Any) -> None:
        """Install the stand-in."""
        self.answers = list(answers)
        self.urls: list[str] = []
        self.waits: list[int] = []
        monkeypatch.setattr(subprocess, "run", self.run)
        monkeypatch.setattr(eol_table.time, "sleep", self.waits.append)

    def run(self, command: list[str], **options: Any) -> SimpleNamespace:
        """Fail as curl does, or return the next answer."""
        assert options["check"]
        assert command[command.index("--proto") + 1] == "=https"
        self.urls.append(command[-1])
        status, text = self.answers.pop(0)
        if not status:
            raise subprocess.CalledProcessError(6, command, stderr=text)
        return SimpleNamespace(stdout=f"{text}\n{status}")


def test_the_request_is_tried_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two failures, and then the table."""
    service = Service(monkeypatch, (0, "down"), (503, "busy"), (200, '[{"cycle": "1"}]\n'))
    assert eol_table.fetch("tool") == [{"cycle": "1"}]
    assert service.urls == ["https://endoflife.date/api/tool.json"] * 3
    assert service.waits == [0, 5, 15]


@pytest.mark.parametrize(
    ("answer", "message"),
    [((503, ""), "status 503"), ((429, ""), "status 429"), ((0, "curl: (6) no host"), "did not answer: curl: .6. no host")],
)
def test_a_service_that_stays_down_fails(monkeypatch: pytest.MonkeyPatch, answer: Any, message: str) -> None:
    """After three requests."""
    service = Service(monkeypatch, *[answer] * 3)
    with pytest.raises(OSError, match=message):
        eol_table.fetch("tool")
    assert len(service.urls) == 3


@pytest.mark.parametrize(
    ("product", "answers", "message"),
    [("tool", [(404, "")], "no product 'tool'"), ("old", [(301, "")], "status 301"), ("tool", [(200, "<html>")], "Expecting value"), ("../x", [], "not a product name")],
)
def test_an_unknown_product_is_not_tried_again(monkeypatch: pytest.MonkeyPatch, product: str, answers: list[Any], message: str) -> None:
    """A second request would get the same answer."""
    service = Service(monkeypatch, *answers)
    with pytest.raises(ValueError, match=message):
        eol_table.fetch(product)
    assert len(service.urls) == len(answers)
