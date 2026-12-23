"""An SBOM that a scanner cannot read as packages is not a pass."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import check_caller_sbom
import pytest

PACKAGE = {"type": "library", "name": "a", "purl": "pkg:cargo/a@1.0.0"}


def take(folder: Path, document: Any) -> int:
    """Write the document and check it."""
    source = folder / "bom.json"
    source.write_text(document if isinstance(document, str) else json.dumps(document))
    return check_caller_sbom.main([str(source), str(folder / "scan-results" / "sbom.json")])


def bom(*components: Any) -> dict[str, Any]:
    """Return a CycloneDX document."""
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "components": list(components)}


def test_the_file_is_copied(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A package inside another component counts."""
    document = bom({"type": "application", "name": "app", "components": [PACKAGE]})
    assert take(tmp_path, document) == 0
    assert json.loads((tmp_path / "scan-results" / "sbom.json").read_text()) == document
    assert "1 packages from" in capsys.readouterr().out


def test_a_library_that_no_scanner_can_match_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The build tool did not write its package URL."""
    assert take(tmp_path, bom(PACKAGE, {"type": "library", "name": "own-code"})) == 0
    assert "::warning::1 libraries have no package URL and are not scanned: own-code" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("document", "message"),
    [
        (bom(), "no component with a package URL"),
        (bom({"type": "library", "name": "a"}), "no component with a package URL"),
        ({"spdxVersion": "SPDX-2.3", "packages": [{}]}, "is not a CycloneDX document"),
        ([PACKAGE], "is not a CycloneDX document"),
        ("<bom/>", "is not JSON"),
    ],
)
def test_nothing_to_scan_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], document: Any, message: str) -> None:
    """No file is left for the scan steps."""
    assert take(tmp_path, document) == 1
    assert message in capsys.readouterr().out
    assert not (tmp_path / "scan-results").exists()


def test_a_missing_file_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Such as a wrong sbom_path."""
    assert check_caller_sbom.main([str(tmp_path / "none.json"), str(tmp_path / "out.json")]) == 1
    assert "there is no SBOM at" in capsys.readouterr().out
