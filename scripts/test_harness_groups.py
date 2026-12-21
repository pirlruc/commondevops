"""Tests that the calls of the harness do not cancel each other (CI-058).

Only GitHub applies a concurrency group, so a local harness run cannot show it.
"""

import re

import caller_harness as ch
import pytest
import yaml

CALLS = ch.caller_workflow(ch.Source(), "a" * 40)["jobs"]
PAIRS = [name for name in CALLS if name.endswith("-pass") and name.replace("-pass", "-fail") in CALLS]


@pytest.mark.parametrize("name", PAIRS)
def test_both_calls_have_their_own_group(name: str) -> None:
    """An input that the group names has another value in each of the two calls."""
    good, bad = CALLS[name], CALLS[name.replace("-pass", "-fail")]
    file = good["uses"].split("@")[0].split("/")[-1]
    text = (ch.ROOT / ".github/workflows" / file).read_text(encoding="utf-8")
    group = yaml.safe_load(text).get("concurrency") or {}
    # Without a cancellation, the second call waits for the first one.
    cancels = group.get("cancel-in-progress") is True
    named = re.findall(r"inputs\.(\w+)", group.get("group", ""))
    assert not cancels or any(good["with"].get(key) != bad["with"].get(key) for key in named)
