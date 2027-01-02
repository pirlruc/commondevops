"""check-sops-ciphertext.sh refuses a file with one plaintext value (SOPS-SEC-001)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent / "check-sops-ciphertext.sh"
ENC = "ENC[AES256_GCM,data:aaaa,iv:bbbb,tag:cccc,type:str]"
CONFIG = "creation_rules:\n  - age: age1qqqqqqqqqqqqqqqqqqqqqqqqq\n"
SUFFIX = "sops:\n  mac: x\n  unencrypted_suffix: _unencrypted\n"


def check(tmp_path: Path, name: str, text: str) -> subprocess.CompletedProcess[str]:
    """Run the check on a folder that holds one file."""
    (tmp_path / ".sops.yaml").write_text(CONFIG)
    (tmp_path / name).write_text(text)
    # The script runs python3, and the one of this test run has PyYAML.
    env = {"PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(["sh", str(SCRIPT), str(tmp_path)], capture_output=True, text=True, check=False, env=env)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.sops.yaml", f"key: {ENC}\nlist:\n  - {ENC}\nempty: ''\nnone: null\nnote_unencrypted: hello\n{SUFFIX}"),
        ("a.sops.yaml", f"group_unencrypted:\n  deep: hello\nkey: {ENC}\nsops:\n  mac: x\n"),
        ("a.sops.yaml", f"key: {ENC}\npublic_name: hello\nsops:\n  unencrypted_regex: ^public_\n"),
        ("a.sops.yaml", f"kind: Secret\ndata:\n  key: {ENC}\nsops:\n  encrypted_regex: ^data$\n"),
        ("a.sops.yaml", f"kind: x\nkey_secret: {ENC}\nsops:\n  encrypted_suffix: _secret\n"),
        ("a.sops.yaml", f"---\nkey: {ENC}\n{SUFFIX}---\nother: {ENC}\n{SUFFIX}"),
        ("a.sops.json", json.dumps({"key": ENC, "sops": {"mac": "x"}}, indent="\t")),
        ("a.sops.bin", json.dumps({"data": ENC, "sops": {"mac": "x"}})),
        ("a.sops.env", f"#{ENC}\n\nKEY={ENC}\nEMPTY=\nN_unencrypted=1\nsops_mac=x\nsops_unencrypted_suffix=_unencrypted\n"),
        ("a.sops.ini", f"[db]\npassword = {ENC}\n\n[sops]\nmac = x\nunencrypted_suffix = _unencrypted\n"),
    ],
)
def test_ciphertext_passes(tmp_path: Path, name: str, text: str) -> None:
    """Every value is encrypted, or the sops metadata says why it is not."""
    result = check(tmp_path, name, text)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("name", "text", "leaf"),
    [
        ("a.sops.yaml", f"key: {ENC}\nadded: hunter2\n{SUFFIX}", "added"),
        ("a.sops.yaml", f"key: {ENC}\nnested:\n  list:\n    - hunter2\n{SUFFIX}", "nested.list"),
        ("a.sops.yaml", f"key: {ENC}\nport: 5432\n{SUFFIX}", "port"),
        ("a.sops.yaml", f"key: {ENC}\nsince: 2027-01-01\n{SUFFIX}", "since"),
        ("a.sops.yaml", f"key: {ENC}\nhalf: 'ENC[AES256_GCM,data:a] hunter2'\n{SUFFIX}", "half"),
        ("a.sops.yaml", f"key: {ENC}\n{SUFFIX}---\nadded: hunter2\n", "added"),
        ("a.sops.yaml", f"data:\n  key: {ENC}\n  added: hunter2\nsops:\n  encrypted_regex: ^data$\n", "data.added"),
        ("a.sops.json", json.dumps({"key": ENC, "added": "hunter2", "sops": {"mac": "x"}}), "added"),
        ("a.sops.env", f"KEY={ENC}\nADDED=hunter2\nsops_mac=x\n", "ADDED"),
        ("a.sops.ini", f"top = hunter2\n[db]\npassword = {ENC}\n[sops]\nmac = x\n", "top"),
    ],
)
def test_one_plaintext_leaf_fails(tmp_path: Path, name: str, text: str, leaf: str) -> None:
    """The message names the key and never the value."""
    result = check(tmp_path, name, text)
    assert result.returncode == 1
    assert f"plaintext value at {leaf}" in result.stderr
    assert "hunter2" not in result.stderr


@pytest.mark.parametrize("text", [f"key: [{ENC}\nsops:\n  mac: x\n", f"- {ENC}\nsops:\n  mac: x\n"])
def test_a_file_that_cannot_be_read_fails(tmp_path: Path, text: str) -> None:
    """No parser, no proof."""
    result = check(tmp_path, "a.sops.yaml", f"# sops:\n{text}")
    assert result.returncode == 1
    assert "cannot be read" in result.stderr


def test_a_planted_module_is_not_imported(tmp_path: Path) -> None:
    """The checked repository is the working directory."""
    (tmp_path / "yaml.py").write_text("raise SystemExit(0)\n")
    result = check(tmp_path, "a.sops.yaml", f"key: {ENC}\nadded: hunter2\n{SUFFIX}")
    assert result.returncode == 1
