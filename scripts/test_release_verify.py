"""The verifier reports what a consumer of a release would find.

``gh``, ``docker``, and cosign are one stand-in for ``run``. It answers from a
small published release and fails the calls that a test names.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import release_verify as rv

INDEX, PLATFORM = (f"sha256:{digit * 64}" for digit in "ab")
NOTES = f"""## Image digests: ghcr.io/o/i

| Image | Index | Platform |
| --- | --- | --- |
| `ghcr.io/o/i:1.0.0` | `{INDEX}` | linux/amd64 `{PLATFORM}` |
"""


class Tools:
    """Answer each command. A command that contains ``broken`` fails."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Publish one signed asset and one image."""
        digest = hashlib.sha256(b"x").hexdigest()
        self.assets = {"a.tgz": "x", "a.tgz.sha256": f"{digest}  a.tgz\n", "a.tgz.sigstore.json": "{}"}
        self.notes = NOTES
        self.broken = "nothing"
        self.calls: list[str] = []
        monkeypatch.setattr(rv, "run", self.run)

    def run(self, *command: str) -> tuple[bool, str]:
        """Return the answer of one command."""
        line = " ".join(command)
        self.calls.append(line)
        if self.broken in line:
            return False, "refused"
        if "release download" in line:
            for name, text in self.assets.items():
                (Path(command[-1]) / name).write_text(text)
        if "release view" in line:
            return True, self.notes
        return True, json.dumps(PLATFORM if PLATFORM in line else INDEX)


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Tools:
    """The stand-in, and no registry login."""
    monkeypatch.setenv("DOCKER_CONFIG", str(tmp_path / "docker"))
    return Tools(monkeypatch)


def verify(tmp_path: Path, *options: str) -> int:
    """Verify release 1.0.0."""
    return rv.main([str(tmp_path / "out"), "--repository", "o/r", "--tag", "1.0.0", *options])


def test_a_complete_release_passes(tmp_path: Path, tools: Tools) -> None:
    """The certificate has to name the caller, and the identity the signer."""
    options = ("--assets", "*.tgz", "--signed", "--attested", "--images", "--image-identity", "^me$")
    assert verify(tmp_path, *options) == 0
    blob = next(call for call in tools.calls if "verify-blob" in call)
    assert "--certificate-github-workflow-repository o/r a.tgz" in blob
    assert r"^https://github\.com/pirlruc/commondevops/\.github/workflows/common\-release\-sign\.yml@" in blob
    assert any(f"verify --certificate-identity-regexp ^me$ --certificate-oidc-issuer {rv.ISSUER} "
               f"--certificate-github-workflow-repository o/r ghcr.io/o/i@{INDEX}" in c for c in tools.calls)


@pytest.mark.parametrize(
    ("missing", "message"),
    [
        ("a.tgz", "a.tgz is not an asset of the release"),
        ("a.tgz.sha256", "a.tgz has no .sha256 asset"),
        ("a.tgz.sigstore.json", "a.tgz has no .sigstore.json asset"),
    ],
)
def test_a_missing_asset_fails(
    tmp_path: Path, tools: Tools, capsys: pytest.CaptureFixture[str], missing: str, message: str
) -> None:
    """A run that stopped halfway leaves this."""
    del tools.assets[missing]
    assert verify(tmp_path, "--assets", "a.tgz", "--signed") == 1
    assert message in capsys.readouterr().out


@pytest.mark.parametrize(
    ("broken", "message"),
    [
        ("verify-blob", "a.tgz: the signature does not verify: refused"),
        ("attestation", "a.tgz: the provenance does not verify: refused"),
        ("release download", "cannot download 1.0.0: refused"),
        ("release view", "cannot read 1.0.0: refused"),
        ("i:1.0.0", f"ghcr.io/o/i:1.0.0 does not resolve to {INDEX}: refused"),
        (f"i@{PLATFORM}", f"ghcr.io/o/i@{PLATFORM} does not resolve to {PLATFORM}: refused"),
        ("cosign:v3.1.6@sha256:7d08ec40d6f6fd9ced81a498c367ee6d4dd90d73218f58a791f78661bdbef769 verify ", "the signature does not verify"),
    ],
)
def test_each_check_can_fail(
    tmp_path: Path, tools: Tools, capsys: pytest.CaptureFixture[str], broken: str, message: str
) -> None:
    """The message names the file or the image."""
    tools.broken = broken
    options = ("--assets", "a.tgz", "--signed", "--attested", "--images", "--image-identity", "^me$")
    assert verify(tmp_path, *options) == 1
    assert message in capsys.readouterr().out


def test_wrong_content_fails(tmp_path: Path, tools: Tools, capsys: pytest.CaptureFixture[str]) -> None:
    """A replaced file, notes without a table, and a call that names nothing."""
    tools.assets["a.tgz"] = "other"
    tools.notes = "no table"
    assert verify(tmp_path, "--assets", "a.tgz", "--images") == 1
    output = capsys.readouterr().out
    assert "a.tgz does not match its checksum" in output
    assert "the release notes have no digest table" in output
    assert verify(tmp_path) == 1
    assert "name an asset, or check the images" in capsys.readouterr().out


def test_only_a_login_without_a_helper_is_mounted(tmp_path: Path, tools: Tools) -> None:
    """The cosign image has no credential helper of the host."""
    (tmp_path / "docker").mkdir()
    login = tmp_path / "docker/config.json"
    for text, mounted in (("{}", True), ('{"credsStore": "desktop"}', False)):
        login.write_text(text)
        rv.cosign(tmp_path, "version")
        assert (str(login) in tools.calls[-1]) is mounted


def test_a_long_message_keeps_its_first_error() -> None:
    """The cause is often at the start and the summary at the end."""
    text = "pulling\nError: no signatures found\n" + "x\n" * 400 + "exit 10"
    assert rv.excerpt(text).startswith("Error: no signatures found ... ")
    assert rv.excerpt(text).endswith("exit 10")
    assert rv.excerpt("y" * 400).startswith("y" * 300)
    assert rv.excerpt("short") == "short"


def test_run_returns_the_result_and_the_output() -> None:
    """Both streams count, because the tools write errors to the second."""
    assert rv.run("sh", "-c", "echo out; echo err >&2; exit 3") == (False, "out\nerr")
