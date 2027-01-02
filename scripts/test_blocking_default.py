"""A call that does not block says so (CMN-BLOCKDEF-001)."""

from __future__ import annotations

import pytest
import yaml
from release_steps import WORKFLOWS


@pytest.mark.parametrize("name", ["common-doc-verify", "common-secrets-sast", "common-supply-chain"])
def test_a_call_without_blocking_gets_a_warning(name: str) -> None:
    """The input is off by default until the next major release, and the job warns."""
    parsed = yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text())
    assert parsed[True]["workflow_call"]["inputs"]["blocking"]["default"] is False
    [job, *_] = parsed["jobs"].values()
    [warn] = [item for item in job["steps"] if item.get("name", "").startswith("Warn that findings")]
    assert warn["if"] == "inputs.blocking == false"
    assert "::warning::" in warn["run"]
