"""Every YAML form of a Trivy ignore entry is checked or reported (CMN-GATEINT-001)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from check_ignore_horizon import check_trivy

TODAY = dt.date(2026, 12, 5)
LIMIT = 30


@pytest.mark.parametrize(
    "text",
    [
        "vulnerabilities:\n  - paths: [x]\n    id: CVE-1\n    expired_at: 2020-01-01\n",
        "vulnerabilities:\n  -\n    id: CVE-1\n",
        "vulnerabilities:\n-   paths: [x]\n    'id': CVE-1\n",
        "vulnerabilities: [{id: CVE-1}]\n",
        "vulnerabilities:\n  [{id: CVE-1}]\n",
        "vulnerabilities:\n  - {id: CVE-1}\n",
        "vulnerabilities:\n  - &a\n    id: CVE-1\n    paths: [x]\n",
        "vulnerabilities: # note\n  - paths: [x]\n    expired_at: 2027-01-04\n",
        '"misconfigurations":\n  - "id": AVD-1\n',
        "{vulnerabilities: [{id: CVE-1}]}\n",
    ],
)
def test_every_form_of_an_entry_is_checked(text: str) -> None:
    """An entry that starts with another key, or in another YAML form, was not seen at all."""
    assert check_trivy(Path("a"), text, TODAY, LIMIT)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "# none\n",
        "---\nvulnerabilities: []\n",
        "vulnerabilities:\n",
        "vulnerabilities:\n  - paths:\n      - x\n    id: CVE-1\n    expired_at: 2027-01-04T00:00:00Z\n",
        "vulnerabilities:\n- id: CVE-1\n  paths:\n  - x\n  - y\n  'expired_at': '2027-01-04'\nsecrets: []\n",
        "secrets:\n  -\n    id: a\n    paths: [x]\n    expired_at: 2027-01-04\n",
    ],
)
def test_valid_forms_pass(text: str) -> None:
    """The order of the keys, the indent, and a time do not matter."""
    assert check_trivy(Path("a"), text, TODAY, LIMIT) == []
