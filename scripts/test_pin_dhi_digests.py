"""Tests for the default file list of pin-dhi-digests.sh."""

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "sha256:" + "a" * 64
# Stands in for docker and cosign: every image has the same digest and a signature.
STUB = f"#!/bin/sh\necho {DIGEST}\n"


def _base_images(root: Path) -> list[str]:
    """Return every FROM line with a dhi.io image. An untouched line keeps its old digest."""
    files = sorted(root.glob("docker/*/Dockerfile*"))
    text = "\n".join(file.read_text(encoding="utf-8") for file in files)
    return [line for line in text.splitlines() if line.startswith("FROM dhi.io/")]


def test_default_list_has_every_dockerfile(tmp_path: Path) -> None:
    """Without arguments, each FROM line below docker/ gets the new digest.

    The script runs on a copy of the tree, because it writes the Dockerfiles.
    """
    for name in ("docker", "scripts"):
        shutil.copytree(ROOT / name, tmp_path / name)
    for name in ("docker", "cosign"):
        (tmp_path / "bin").mkdir(exist_ok=True)
        (tmp_path / "bin" / name).write_text(STUB, encoding="utf-8")
        (tmp_path / "bin" / name).chmod(0o755)

    script = str(tmp_path / "scripts" / "pin-dhi-digests.sh")
    path = f"{tmp_path / 'bin'}:{os.environ['PATH']}"
    subprocess.run(["bash", script], check=True, env={**os.environ, "PATH": path})

    images = _base_images(tmp_path)
    assert images
    assert [line for line in images if DIGEST not in line] == []
