"""Replace ``${{ }}`` expressions in the values of a workflow file.

A value that is one expression keeps the type of its result, so a boolean input
stays a boolean. An expression inside other text becomes text, as in Actions.
An ``if`` can leave the braces out.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from actions_expr import evaluate, text_of

_TEMPLATE = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)


def render(value: Any, contexts: Mapping[str, Any]) -> Any:
    """Replace each ``${{ }}`` in a YAML value. A lone expression keeps its type."""
    if not isinstance(value, str):
        return value
    if (whole := _TEMPLATE.fullmatch(value.strip())) and value.count("${{") == 1:
        return evaluate(whole.group(1), contexts)
    return _TEMPLATE.sub(lambda found: text_of(evaluate(found.group(1), contexts)), value)


def condition(value: Any, contexts: Mapping[str, Any]) -> bool:
    """Return the result of an ``if:`` value. No value is true."""
    if value is None:
        return True
    if isinstance(value, str) and "${{" not in value:
        return bool(evaluate(value, contexts))
    return bool(render(value, contexts))


def render_all(values: Mapping[str, Any] | None, contexts: Mapping[str, Any]) -> dict[str, str]:
    """Return a mapping, such as ``env``, with each value rendered as text."""
    return {key: text_of(render(value, contexts)) for key, value in (values or {}).items()}
