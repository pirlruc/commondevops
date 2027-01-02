# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Errors raised while reading an issues manifest."""

from __future__ import annotations


class ManifestError(ValueError):
    """Raised when the manifest is missing required fields or GitHub state."""
