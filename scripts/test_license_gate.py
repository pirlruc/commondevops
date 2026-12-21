"""The deny-list license gate reads the fields that syft fills (SC-LIC-001).

syft writes NOASSERTION as the concluded license of every package and puts the
real one in ``licenseDeclared``. The gate once read only the first field, so a
denied license always passed. A gate without an SBOM has nothing to check, and
that is a failure and not a pass (CI-035).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import license_gate
import pytest


@pytest.fixture
def gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Return a runner that writes an SBOM and calls the gate."""

    def _run(document: object, deny: str = '["GPL"]', exclude: str = "") -> int:
        """Run the gate on one document. A string is written as it is."""
        sbom = tmp_path / "sbom.json"
        sbom.write_text(document if isinstance(document, str) else json.dumps(document))
        monkeypatch.setenv("SPDX_SBOM_PATH", str(sbom))
        monkeypatch.setenv("LICENSE_DENY_LIST", deny)
        monkeypatch.setenv("LICENSE_GATE_EXCLUDE", exclude)
        return license_gate.main()

    return _run


def package(concluded: str | None, declared: str | None) -> dict[str, Any]:
    """Return an SBOM with one package."""
    return {"packages": [{"name": "lib", "licenseConcluded": concluded, "licenseDeclared": declared}]}


@pytest.mark.parametrize(
    ("concluded", "declared", "code"),
    [
        ("NOASSERTION", "GPL-3.0-only", 1),
        ("GPL-3.0-only", "NOASSERTION", 1),
        ("MIT", "GPL-3.0-only", 1),
        (None, "gpl-2.0", 1),
        ("NOASSERTION", "MIT", 0),
        ("NOASSERTION", "NOASSERTION", 0),
        ("NONE", None, 0),
    ],
)
def test_both_license_fields_count(gate: Any, concluded: str | None, declared: str | None, code: int) -> None:
    """A denied license in either field fails."""
    assert gate(package(concluded, declared)) == code


def test_an_excluded_package_passes(gate: Any) -> None:
    """The exclusion names a package exactly."""
    assert gate(package("NOASSERTION", "GPL-3.0-only"), exclude="other, lib") == 0
    assert gate(package("NOASSERTION", "GPL-3.0-only"), exclude="li") == 1


@pytest.mark.parametrize("document", ["not json", [], {}, {"packages": None}, {"packages": ["x"]}])
def test_an_unusable_sbom(gate: Any, document: object) -> None:
    """A document without a package list fails. An odd entry is only skipped."""
    expected = 0 if document == {"packages": ["x"]} else 3
    assert gate(document) == expected


def test_a_missing_sbom_fails(gate: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No SBOM means that nothing was checked."""
    monkeypatch.setenv("LICENSE_DENY_LIST", '["GPL"]')
    monkeypatch.setenv("SPDX_SBOM_PATH", str(tmp_path / "none.json"))
    assert license_gate.main() == 3


@pytest.mark.parametrize("deny", ["{}", "[", '"GPL"'])
def test_an_invalid_deny_list_is_reported(gate: Any, deny: str) -> None:
    """The error is a message with exit code 2."""
    assert gate(package("MIT", "MIT"), deny=deny) == 2


@pytest.mark.parametrize(
    ("text", "code"),
    [('license_deny_list: ["AGPL", null, " "]\n', 1), ("other: 1\n", 2), ("license_deny_list: [x]\n", 2), (None, 2)],
)
def test_an_empty_input_uses_the_thresholds(
    gate: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str | None, code: int
) -> None:
    """A missing or broken thresholds file fails closed."""
    path = tmp_path / "thresholds.yml"
    if text is not None:
        path.write_text(text)
    monkeypatch.setenv("THRESHOLDS_PATH", str(path))
    assert gate(package("NOASSERTION", "AGPL-3.0-only"), deny="[]") == code
