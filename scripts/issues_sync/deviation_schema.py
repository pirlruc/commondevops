# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""JSON Schema validation for docs/guardrail-deviations.yml (S6).

Validates the consumer's deviation file against the pinned guardrails pack's
`schema/guardrail-deviations.schema.json` (Draft 2020-12 with date format
checking). YAML date objects are normalized to ISO-8601 strings before
validation. Skips cleanly when the pinned pack is an uninitialized gitlink
or when optional `jsonschema` is unavailable in minimal environments.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import yaml


def _load_jsonschema() -> Any:
    """Return the jsonschema module when installed, else None.

    Kept as a lazy import so minimal Python environments without jsonschema
    still run the ID, review-date, and epic-existence checks.
    """
    try:
        import jsonschema
    except ImportError:
        return None
    return jsonschema


def _normalize_dates(value: object) -> object:
    """Recursively convert YAML date/datetime objects to ISO-8601 strings.

    PyYAML parses unquoted YYYY-MM-DD scalars as ``datetime.date``, whereas
    JSON Schema ``format: date`` expects string instances.
    """
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _normalize_dates(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize_dates(item) for item in value]
    return value


def check_deviation_schema(deviations_path: Path, guardrails_root: Path) -> list[str]:
    """Validate ``deviations_path`` against the pinned pack's deviation JSON Schema.

    Returns a sorted list of schema violation messages, or an empty list when
    the deviations file is valid, absent, or the pack schema is not checked out.
    """
    if not deviations_path.is_file():
        return []
    schema_path = guardrails_root / "schema" / "guardrail-deviations.schema.json"
    js = _load_jsonschema()
    if not schema_path.is_file() or js is None:
        return []
    data = yaml.safe_load(deviations_path.read_text(encoding="utf-8")) or {}
    normalized = _normalize_dates(data)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = js.Draft202012Validator(
        schema,
        format_checker=js.FormatChecker(),
    )
    errors = sorted(validator.iter_errors(normalized), key=lambda err: list(err.absolute_path))
    return [f"{deviations_path} schema error: {err.message}" for err in errors]
