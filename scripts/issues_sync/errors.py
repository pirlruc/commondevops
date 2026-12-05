"""Errors raised while reading an issues manifest."""

from __future__ import annotations


class ManifestError(ValueError):
    """Raised when the manifest is missing required fields or GitHub state."""
