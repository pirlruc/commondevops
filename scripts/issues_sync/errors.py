# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Errors raised while reading an issues manifest."""

from __future__ import annotations


class ManifestError(ValueError):
    """Raised when the manifest is missing required fields or GitHub state."""
