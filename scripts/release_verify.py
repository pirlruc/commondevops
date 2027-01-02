#!/usr/bin/env python3
"""Verify a published release from the side of a consumer (SC-SIGN-001, SC-PROV-001).

The files are downloaded from the release, so a tag run that stopped halfway
shows up as a missing asset. With ``--images`` each digest in the digest tables
of the release notes has to resolve, and each tag has to point to its digest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path

COSIGN = "ghcr.io/sigstore/cosign/cosign:v3.1.6@sha256:7d08ec40d6f6fd9ced81a498c367ee6d4dd90d73218f58a791f78661bdbef769"
ISSUER = "https://token.actions.githubusercontent.com"
LONGEST = 300
DERIVED = (".sha256", ".sigstore.json")
_SHA = r"sha256:[0-9a-f]{64}"
_ROW = re.compile(rf"^\| `(\S+?):([\w.-]+)` \| `({_SHA})` \| \S+ `({_SHA})` \|", re.MULTILINE)


def run(*command: str) -> tuple[bool, str]:
    """Run a command and return whether it passed, with its output."""
    done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=180)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def excerpt(output: str) -> str:
    """Return the first line with an error and the end of a long output."""
    if len(output) <= LONGEST:
        return output
    first = next((line.strip() for line in output.splitlines() if "error" in line.lower()), output.splitlines()[0])
    return f"{first[:LONGEST]} ... {output[-LONGEST:]}"


def cosign(folder: Path, *args: str) -> tuple[bool, str]:
    """Run the pinned cosign image with a folder and the registry login of this user."""
    login = Path(os.environ.get("DOCKER_CONFIG", Path.home() / ".docker")) / "config.json"
    mounts = ["-v", f"{folder.resolve()}:/work:ro"]
    # A credential helper of the host does not exist in the image.
    if login.is_file() and not json.loads(login.read_text(encoding="utf-8")).get("credsStore"):
        mounts += ["-v", f"{login}:/docker/config.json:ro", "-e", "DOCKER_CONFIG=/docker"]
    user = f"{os.getuid()}:{os.getgid()}"
    base = ["docker", "run", "--rm", "--user", user, "--tmpfs", "/tmp:mode=1777", "-e", "HOME=/tmp", "-w", "/work"]
    return run(*base, *mounts, COSIGN, *args)


def expected(names: list[str], present: set[str]) -> tuple[list[str], list[str]]:
    """Match the expected names with the assets.

    Args:
        names: File names or globs.
        present: Names of the published assets.

    Returns:
        The assets to verify, and one problem for each name without an asset.
    """
    assets = {name for name in present if not name.endswith(DERIVED)}
    found = {name: {asset for asset in assets if fnmatch(asset, name)} for name in names}
    problems = [f"{name} is not an asset of the release" for name, matches in found.items() if not matches]
    return sorted(set().union(*found.values())), problems


def checksum(folder: Path, name: str) -> Iterator[str]:
    """Yield the problem of one checksum file."""
    path = folder / f"{name}.sha256"
    if not path.is_file():
        yield f"{name} has no .sha256 asset"
    elif path.read_text(encoding="utf-8").split()[:1] != [hashlib.sha256((folder / name).read_bytes()).hexdigest()]:
        yield f"{name} does not match its checksum"


def signature(folder: Path, name: str, repository: str, signer: str) -> Iterator[str]:
    """Yield the problem of one signature bundle.

    Args:
        folder: The downloaded assets.
        name: The signed file.
        repository: ``owner/name`` that has to be in the certificate.
        signer: Path of the signing workflow, ``owner/repo/.github/workflows/file``.
    """
    if not (folder / f"{name}.sigstore.json").is_file():
        yield f"{name} has no .sigstore.json asset"
        return
    passed, output = cosign(
        folder, "verify-blob", "--bundle", f"{name}.sigstore.json",
        "--certificate-identity-regexp", f"^https://github\\.com/{re.escape(signer)}@",
        "--certificate-oidc-issuer", ISSUER, "--certificate-github-workflow-repository", repository, name,
    )
    if not passed:
        yield f"{name}: the signature does not verify: {excerpt(output)}"


def provenance(folder: Path, name: str, repository: str, signer: str) -> Iterator[str]:
    """Yield the problem of the build provenance of one file."""
    command = ["gh", "attestation", "verify", str(folder / name), "--repo", repository, "--signer-workflow", signer]
    passed, output = run(*command)
    if not passed:
        yield f"{name}: the provenance does not verify: {excerpt(output)}"


def digest_of(reference: str) -> str:
    """Return the digest that a reference resolves to, or the message of the registry."""
    passed, output = run("docker", "buildx", "imagetools", "inspect", "--format", "{{json .Manifest.Digest}}", reference)
    return str(json.loads(output)) if passed else excerpt(output)


def image_signatures(references: list[str], identity: str, repository: str) -> Iterator[str]:
    """Yield the problem of each image without a valid signature."""
    for reference in references:
        options = ("--certificate-identity-regexp", identity, "--certificate-oidc-issuer", ISSUER)
        bound = ("--certificate-github-workflow-repository", repository)
        passed, output = cosign(Path(), "verify", *options, *bound, reference)
        if not passed:
            yield f"{reference}: the signature does not verify: {excerpt(output)}"


def image_problems(body: str, identity: str, repository: str) -> Iterator[str]:
    """Yield the problems of the digest tables in the release notes.

    Args:
        body: Release notes.
        identity: Certificate identity regexp of the images. Empty skips the signature.
        repository: ``owner/name`` that has to be in the certificate of an image.
    """
    rows = _ROW.findall(body)
    if not rows:
        yield "the release notes have no digest table"
    wanted: dict[str, str] = {}
    for name, tag, index, platform in rows:
        wanted |= {f"{name}:{tag}": index, f"{name}@{index}": index, f"{name}@{platform}": platform}
    for reference, digest in wanted.items():
        if (current := digest_of(reference)) != digest:
            yield f"{reference} does not resolve to {digest}: {current}"
    if identity:
        signed = sorted({f"{name}@{index}" for name, _, index, _ in rows})
        yield from image_signatures(signed, identity, repository)


def asset_problems(options: argparse.Namespace, folder: Path) -> Iterator[str]:
    """Yield the problems of the expected assets."""
    assets, missing = expected(options.assets.split(), {path.name for path in folder.iterdir()})
    yield from missing
    for name in assets:
        problems = list(checksum(folder, name))
        if options.signed:
            problems += signature(folder, name, options.repository, options.signer)
        if options.attested:
            problems += provenance(folder, name, options.repository, options.signer)
        print(f"{'FAILED' if problems else 'ok'}: {name}")
        yield from problems


def _arguments(argv: list[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Empty folder for the assets")
    parser.add_argument("--repository", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--assets", default="", help="File names or globs, separated by white space")
    parser.add_argument("--signer", default="pirlruc/commondevops/.github/workflows/common-release-sign.yml")
    parser.add_argument("--signed", action="store_true")
    parser.add_argument("--attested", action="store_true")
    parser.add_argument("--images", action="store_true")
    parser.add_argument("--image-identity", default="")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    """Download the release and verify it."""
    options = _arguments(argv)
    source = ("--repo", options.repository)
    problems: list[str] = [] if options.assets.split() or options.images else ["name an asset, or check the images"]
    if options.assets.split():
        options.folder.mkdir(parents=True, exist_ok=True)
        passed, output = run("gh", "release", "download", options.tag, *source, "--dir", str(options.folder))
        problems += asset_problems(options, options.folder) if passed else [f"cannot download {options.tag}: {output}"]
    if options.images:
        passed, output = run("gh", "release", "view", options.tag, *source, "--json", "body", "--jq", ".body")
        found = image_problems(output, options.image_identity, options.repository)
        problems += found if passed else [f"cannot read {options.tag}: {output}"]
    for problem in problems:
        print(f"::error::{problem}")
    print(f"{options.tag}: {len(problems)} problems")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
