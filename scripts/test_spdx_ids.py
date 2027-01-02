"""A deny entry that names no license fails the step (CI-035, CMN-DEPLICENSE-001)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import dependency_licenses as dl
import pytest


@pytest.mark.parametrize("entry", ["GPL-3.0-onyl", "GPL", "Commons-Clause", "Classpath-exception-2.0", "MIT++"])
def test_an_unknown_id_fails_and_is_named(entry: str) -> None:
    """A typo would deny nothing."""
    with pytest.raises(ValueError, match=f"'{entry.lower()}'".replace("+", "[+]")):
        dl.deny_list(f"MIT, {entry}")


@pytest.mark.parametrize("entry", ["GPL-2.0", "GPL-2.0+", "AGPL-3.0-only", "Apache-2.0+", "LicenseRef-scancode-x"])
def test_current_old_and_own_names_pass(entry: str) -> None:
    """The old names and a ``LicenseRef-`` are accepted on purpose."""
    assert len(dl.deny_list(entry)) == 1


def test_the_list_is_the_recorded_one() -> None:
    """The header's sha256 is of the ids below it."""
    lines = Path(dl.__file__).with_name("spdx-license-ids.txt").read_text(encoding="utf-8").splitlines(True)
    ids = "".join(line for line in lines if not line.startswith("#"))
    assert f"# sha256: {hashlib.sha256(ids.encode()).hexdigest()}\n" in lines
