# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408) tests/test_contract_lock.py
"""The contract lock fails on a changed file, a changed release, and an unsafe path."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

import contract_lock as lock

OLD, NEW = b'{"v": 1}\n', b'{"v": 2}\n'


def write_lock(root: Path, **changes: object) -> Path:
    entry = {
        "source": "api/openapi.json",
        "path": "contract/openapi.json",
        "sha256": lock.digest(OLD),
    }
    doc = {"repository": "org/api", "tag": "1.0.0", "files": [entry], **changes}
    path = root / lock.DEFAULT_LOCK
    path.write_text(json.dumps(doc))
    return path


@pytest.fixture
def client(tmp_path: Path) -> Path:
    write_lock(tmp_path)
    (tmp_path / "contract").mkdir()
    (tmp_path / "contract" / "openapi.json").write_bytes(OLD)
    return tmp_path


def run(root: Path, *args: str) -> int:
    return lock.main(["--root", str(root), *args])


def serve(monkeypatch: pytest.MonkeyPatch, data: bytes) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout=data)

    monkeypatch.setattr(subprocess, "run", fake)
    return calls


def test_check_needs_no_network(client: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = serve(monkeypatch, OLD)
    assert run(client, "check") == 0
    assert calls == []


def test_changed_and_missing_files_fail(client: Path) -> None:
    target = client / "contract" / "openapi.json"
    target.write_bytes(NEW)
    assert run(client, "check") == 1
    target.unlink()
    assert run(client, "check") == 1


def test_release_is_compared_on_request(client: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = serve(monkeypatch, OLD)
    assert run(client, "check", "--release") == 0
    assert calls[0][-1] == "repos/org/api/contents/api/openapi.json?ref=refs/tags/1.0.0"
    serve(monkeypatch, NEW)
    assert run(client, "check", "--release") == 1


def test_update_moves_files_and_lock(client: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    serve(monkeypatch, NEW)
    assert run(client, "update", "1.1.0") == 0
    assert (client / "contract" / "openapi.json").read_bytes() == NEW
    doc = json.loads((client / lock.DEFAULT_LOCK).read_text())
    assert (doc["tag"], doc["files"][0]["sha256"]) == ("1.1.0", lock.digest(NEW))
    assert run(client, "check") == 0


def test_release_asset_source(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = serve(monkeypatch, OLD)
    assert lock.fetch("org/api", "1.0.0", "asset:openapi.json") == OLD
    assert calls[0][:3] == ["gh", "release", "download"]


@pytest.mark.parametrize(
    "error", [FileNotFoundError(), subprocess.CalledProcessError(1, "gh", stderr=b"not found")]
)
def test_failed_fetch_writes_nothing(
    client: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    before = (client / lock.DEFAULT_LOCK).read_text()

    def fail(*_args: object, **_kwargs: object) -> None:
        raise error

    monkeypatch.setattr(subprocess, "run", fail)
    assert run(client, "update", "1.1.0") == 2
    assert (client / lock.DEFAULT_LOCK).read_text() == before
    assert (client / "contract" / "openapi.json").read_bytes() == OLD


GOOD = {"source": "a.json", "path": "a.json", "sha256": "0" * 64}


@pytest.mark.parametrize(
    "changes",
    [
        {"files": []},
        {"files": ["a.json"]},
        {"files": [{**GOOD, "path": "../a.json"}]},
        {"files": [{**GOOD, "path": "/etc/a.json"}]},
        {"files": [{**GOOD, "source": "asset:../a.json"}]},
        {"files": [{**GOOD, "source": None}]},
        {"files": [{**GOOD, "sha256": "abc"}]},
        {"files": [GOOD, GOOD]},
        {"repository": "org"},
        {"tag": "--help"},
    ],
)
def test_invalid_lock_is_rejected(tmp_path: Path, changes: dict[str, Any]) -> None:
    write_lock(tmp_path, **changes)
    assert run(tmp_path, "check") == 2


def test_unreadable_lock_is_rejected(tmp_path: Path) -> None:
    assert run(tmp_path, "check") == 2
    (tmp_path / lock.DEFAULT_LOCK).write_text("{")
    assert run(tmp_path, "check") == 2
