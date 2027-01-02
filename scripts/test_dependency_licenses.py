"""An or-later licence is not the denied only licence (CMN-DEPLICENSE-001, SC-LIC-001)."""

from __future__ import annotations

import pytest
from dependency_changes import change, check


@pytest.mark.parametrize(
    ("deny", "license_text", "code"),
    [
        ("GPL-2.0-only", "GPL-2.0-only", 1),
        ("GPL-2.0-only", "GPL-2.0-or-later", 0),
        ("GPL-3.0-only", "GPL-2.0-or-later", 0),
        ("GPL-2.0-or-later", "GPL-2.0-or-later", 1),
        ("GPL-2.0-or-later", "GPL-2.0-only", 0),
        ("GPL-2.0-only, GPL-2.0-or-later", "GPL-2.0-or-later", 1),
        ("GPL-3.0-only", "MIT OR GPL-3.0-only", 0),
        ("GPL-2.0-only", "GPL-2.0-only AND MIT", 1),
        ("GPL-2.0-only", "GPL-2.0-or-later AND MIT", 0),
        ("gpl-2.0-only", "GPL-2.0-ONLY", 1),
        # The old spellings, which the licence API of GitHub still answers with.
        ("GPL-2.0-only", "GPL-2.0", 1),
        ("GPL-2.0-only", "GPL-2.0+", 0),
        ("GPL-2.0+", "GPL-2.0-or-later", 1),
        ("GPL-2.0", "GPL-2.0-only", 1),
        ("LGPL-2.1-only", "LGPL-2.1", 1),
        ("GPL-2.0-only", "LGPL-2.0-only", 0),
        ("AGPL-3.0-only", "LicenseRef-clearlydefined-OTHER", 0),
    ],
)
def test_each_form_is_denied_by_its_own_name(
    monkeypatch: pytest.MonkeyPatch, deny: str, license_text: str, code: int
) -> None:
    """A deny of one form does not reach the other."""
    assert check(monkeypatch, deny, [change(license_text)])[0] == code


def test_a_finding_names_the_package(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The log says what to change."""
    check(monkeypatch, "GPL-2.0-only", [change("GPL-2.0-only", name="left")])
    assert "uv.lock: left@1.0: GPL-2.0-only (denied: gpl-2.0-only)" in capsys.readouterr().err


@pytest.mark.parametrize("license_text", [None, "NOASSERTION"])
def test_a_package_without_a_licence_is_named_and_passes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], license_text: str | None
) -> None:
    """The action reports these too, and does not fail on them."""
    assert check(monkeypatch, "GPL-2.0-only", [change(license_text, name="bare")])[0] == 0
    assert "no license found for uv.lock: bare@1.0" in capsys.readouterr().out
