"""The installer replaces a tool on PATH that is not at the pinned release (CI-039).

The runner image ships its own shellcheck, so a lint result depended on the
image of the day. The CI images build some tools from source. Those report no
release, and the image digest already pins them.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent


def executable(path: Path, body: str) -> None:
    """Write a stub program."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def install(tmp_path: Path, version_output: str | None, pin: str = "9.9.9") -> subprocess.CompletedProcess[str]:
    """Run the installer for hadolint. The stub download is always 9.9.9.

    Args:
        tmp_path: Test directory.
        version_output: What the tool on PATH prints. None means no tool.
        pin: The pinned release.

    Returns:
        The finished process.
    """
    for name in ("install-common-tools.sh", "fetch-verified.sh"):
        (tmp_path / name).write_text((SCRIPTS / name).read_text())
    if version_output is not None:
        executable(tmp_path / "bin" / "hadolint", f"echo '{version_output}'")
    # The download writes a program that reports the pinned version.
    executable(
        tmp_path / "bin" / "curl",
        'while [ "$1" != "--output" ]; do shift; done\n'
        'printf \'#!/bin/sh\\necho "hadolint 9.9.9"\\n\' > "$2"',
    )
    executable(tmp_path / "bin" / "sha256sum", "echo stub-sum")
    env = {
        "HOME": str(tmp_path / "home"),
        "PATH": f"{tmp_path / 'bin'}{os.pathsep}/usr/bin{os.pathsep}/bin",
        "INSTALL_ONLY": "hadolint",
        "HADOLINT_VERSION": pin,
        "HADOLINT_SHA256": "stub-sum",
    }
    return subprocess.run(
        ["bash", str(tmp_path / "install-common-tools.sh")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("output", "installed"),
    [
        (None, True),
        ("Haskell Dockerfile Linter 2.12.0", True),
        ("Haskell Dockerfile Linter 9.9.90", True),
        ("Haskell Dockerfile Linter 9.9.9", False),
        ("Version: dev", False),
        ("v0.0.0-20260330174717-914e7df21a07", False),
    ],
)
def test_only_the_pinned_release_is_kept(tmp_path: Path, output: str | None, installed: bool) -> None:
    """Another release is replaced. A source build has no release to compare."""
    result = install(tmp_path, output)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "home" / ".local" / "bin" / "hadolint").exists() is installed


def test_an_unversioned_build_is_named(tmp_path: Path) -> None:
    """The log says that the version could not be compared."""
    assert "reports no release" in install(tmp_path, "Version: dev").stdout


def test_a_wrong_download_fails(tmp_path: Path) -> None:
    """A download that is still not the pinned version is an error."""
    result = install(tmp_path, None, pin="8.8.8")
    assert result.returncode == 1
    assert "not 8.8.8" in result.stderr


def test_fetch_works_without_curl(tmp_path: Path) -> None:
    """The CI images have Python and no curl."""
    source = tmp_path / "source.txt"
    source.write_text("payload")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("sha256sum", "awk", "python3", "rm", "sleep"):
        found = subprocess.run(["which", tool], capture_output=True, text=True, check=True)
        (bin_dir / tool).symlink_to(found.stdout.strip())
    digest = subprocess.run(["sha256sum", source], capture_output=True, text=True, check=True).stdout.split()[0]
    # The fallback takes https only, so the interpreter of the test answers for the server.
    (tmp_path / "sitecustomize.py").write_text(
        "import io, urllib.request\n"
        "class Answer(io.BytesIO):\n"
        "    def geturl(self):\n"
        "        return 'https://x.invalid/source.txt'\n"
        "urllib.request.urlopen = lambda url, timeout: Answer(b'payload')\n"
    )
    script = f'source {SCRIPTS}/fetch-verified.sh; fetch_verified "https://x.invalid/source.txt" "{tmp_path}/out" {digest}'
    env = {"PATH": str(bin_dir), "PYTHONPATH": str(tmp_path)}
    result = subprocess.run(["/bin/bash", "-c", script], env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out").read_text() == "payload"
