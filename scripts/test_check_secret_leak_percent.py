"""The leak search finds a value that a client percent-encoded (CMN-SEC-01)."""

from __future__ import annotations

from pathlib import Path

import check_secret_leak as leak
import pytest
from test_check_secret_leak import VALUE, check, work

__all__ = ["work"]

@pytest.mark.parametrize(
    ("value", "logged"),
    [
        (VALUE, "q=Zo%C3%AB%2BQuill%2F7731%3F"),
        (VALUE, "q=zo%c3%ab%2bquill%2f7731%3f"),
        ("Pass word/(1)!", "q=Pass+word%2F%281%29%21"),
        ("Pass word/(1)!", "q=Pass%20word%2F(1)!"),
        ("Pass word/(1)!", "/Pass%20word/%281%29%21"),
    ],
)
def test_a_percent_encoded_value_is_found(
    work: Path, capsys: pytest.CaptureFixture[str], value: str, logged: str
) -> None:
    """An access log holds a query string as the client encoded it."""
    (work / "markers").write_text(f"name={value}\n")
    (work / "access.log").write_text(f"GET {logged} 200\n")
    assert check(work, "access.log") == 1
    assert "has the marker name (percent-encoded)" in capsys.readouterr().out


def test_a_value_without_a_reserved_character_has_no_second_form() -> None:
    """The plain form already finds it."""
    assert "percent-encoded" not in leak.forms("marker-value-042")
