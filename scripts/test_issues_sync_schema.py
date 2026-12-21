"""The deviation file is validated against the JSON schema of the pinned pack."""

from __future__ import annotations

import json
from pathlib import Path

from issues_sync.deviation_check import check_deviation_schema, deviation_id_errors

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "properties": {
        "deviations": {
            "type": "array",
            "items": {"required": ["id", "review"], "dependentRequired": {"org_default": ["key"]}},
        }
    },
}


def write_pack(root: Path, deviations: str) -> Path:
    """Write the schema under ``root`` and return the deviation file."""
    (root / "schema").mkdir()
    (root / "schema" / "guardrail-deviations.schema.json").write_text(json.dumps(SCHEMA))
    path = root / "guardrail-deviations.yml"
    path.write_text(deviations)
    return path


def test_schema_error_is_reported(tmp_path: Path) -> None:
    """jsonschema is installed, so a bad entry cannot pass in silence."""
    path = write_pack(
        tmp_path, "deviations:\n  - id: CI-032\n    org_default: 95\n    review: 2099-01-01\n"
    )
    errors = check_deviation_schema(path, tmp_path)
    assert len(errors) == 1
    assert "key" in errors[0]


def test_valid_and_absent_files_pass(tmp_path: Path) -> None:
    """A valid entry and a missing file have no error."""
    path = write_pack(tmp_path, "deviations:\n  - id: CI-032\n    review: 2099-01-01\n")
    assert check_deviation_schema(path, tmp_path) == []
    assert check_deviation_schema(tmp_path / "absent.yml", tmp_path) == []


def test_empty_list_and_missing_id(tmp_path: Path) -> None:
    """No entry passes. An entry without an id fails."""
    path = tmp_path / "guardrail-deviations.yml"
    path.write_text("deviations: []\n")
    assert deviation_id_errors(path, tmp_path) == []
    path.write_text("deviations:\n  - why: x\n")
    assert deviation_id_errors(path, tmp_path) == [f"{path} has an entry with no id"]
