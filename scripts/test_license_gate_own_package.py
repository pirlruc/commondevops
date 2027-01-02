"""The caller's own package is left out by its exact name, and by nothing else (SC-LIC-005)."""

from __future__ import annotations

import json
from pathlib import Path

import license_gate
import pytest
import yaml

OWN = "@me/app"
WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "common-supply-chain.yml"


def gate(root: Path, monkeypatch: pytest.MonkeyPatch, own: str, *names: str) -> int:
    """Run the gate on packages that all have a denied licence."""
    packages = [{"name": name, "licenseDeclared": "AGPL-3.0-only"} for name in names]
    (root / "sbom.json").write_text(json.dumps({"packages": packages}))
    monkeypatch.setenv("SPDX_SBOM_PATH", str(root / "sbom.json"))
    monkeypatch.setenv("LICENSE_DENY_LIST", '["AGPL-3.0"]')
    monkeypatch.setenv("LICENSE_GATE_EXCLUDE", "")
    monkeypatch.setenv("LICENSE_OWN_PACKAGE", own)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(root / "summary.md"))
    return license_gate.main()


def test_the_own_package_is_left_out_and_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The log and the job summary say what was not compared."""
    assert gate(tmp_path, monkeypatch, OWN, OWN) == 0
    assert "left out the own package '@me/app'" in capsys.readouterr().out
    assert "`@me/app`" in (tmp_path / "summary.md").read_text()


def test_a_third_party_package_still_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same licence is still denied for every other name."""
    assert gate(tmp_path, monkeypatch, OWN, OWN, "@me/app-extra") == 1
    err = capsys.readouterr().err
    assert "@me/app-extra" in err
    assert "  - @me/app:" not in err


def test_a_name_that_is_not_in_the_sbom_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A renamed package must not leave a dead exemption."""
    assert gate(tmp_path, monkeypatch, "old-name", OWN) == 1
    assert "'old-name' is not in the SBOM" in capsys.readouterr().err


@pytest.mark.parametrize("own", ["@me/*", "app?", "a,b", "a b", "^app$", "app|other", "[ab]"])
def test_a_pattern_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, own: str) -> None:
    """Only one exact name is accepted."""
    assert gate(tmp_path, monkeypatch, own, own) == 2


def test_an_empty_input_changes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every package is compared."""
    assert gate(tmp_path, monkeypatch, "", OWN) == 1
    assert not (tmp_path / "summary.md").exists()


def test_the_workflow_passes_its_input_to_the_gate() -> None:
    """The input reaches the one step that reads it."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow[True]
    for event in ("workflow_call", "workflow_dispatch"):
        assert triggers[event]["inputs"]["license_own_package"]["default"] == ""
    [step] = [step for step in workflow["jobs"]["supply-chain"]["steps"] if step.get("id") == "spdx_deny"]
    assert step["env"]["LICENSE_OWN_PACKAGE"] == "${{ inputs.license_own_package }}"
