#!/usr/bin/env python3
"""Find the digest of the newest release that published an image (CI-029, CI-062).

RESCANS and POSTURE hold JSON arrays of scan entries. An entry
with ``release_image`` (and an optional ``tag_suffix``) has no digest of its own.
The digest comes from the section that common-release-digests writes in the
release notes of REPOSITORY. A newer release that published the image without that
section fails, because the scan would read an old image. A scheduled build moves
``latest`` without a release, so ``latest`` counts when it is another image.

The output maps ``results_artifact`` to ``tag@digest``. It holds no image name,
because Actions drops an output that contains a secret, and the owner can be one.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from typing import Any

IMAGE = re.compile(r"ghcr\.io/[a-z0-9._-]+(/[a-z0-9._-]+)+")
SUFFIX = re.compile(r"(-[a-z0-9.-]+)?")
DIGEST = r"sha256:[0-9a-f]{64}"
ABSENT = ("manifest unknown", "no such manifest", "not found")


def releases(repository: str) -> list[dict[str, Any]]:
    """Return the published releases, newest first."""
    path = f"repos/{repository}/releases?per_page=100"
    pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", path], text=True))
    return [item for page in pages for item in page if not item["draft"] and not item["prerelease"]]


def is_published(reference: str) -> bool:
    """Return whether the registry has a tag. An error other than a missing tag is raised."""
    command = ["docker", "manifest", "inspect", reference]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    if done.returncode == 0:
        return True
    if any(text in done.stderr.lower() for text in ABSENT):
        return False
    raise ValueError(f"cannot read {reference}: {done.stderr.strip()}")


def latest_digest(reference: str) -> str:
    """Return the linux/amd64 digest of a moving tag, or an empty string without the tag."""
    if not is_published(reference):
        return ""
    found = json.loads(subprocess.check_output(["docker", "manifest", "inspect", "--verbose", reference], text=True))
    if isinstance(found, dict):
        return str(found["Descriptor"]["digest"])
    for item in found:
        platform = item["Descriptor"].get("platform") or {}
        if (platform.get("os"), platform.get("architecture")) == ("linux", "amd64"):
            return str(item["Descriptor"]["digest"])
    raise ValueError(f"{reference} has no linux/amd64 image")


def newest_image(image: str, suffix: str, reference: str) -> str:
    """Return ``tag@digest`` of ``latest`` when a rebuild moved it, or else the release.

    Args:
        image: Image name without a tag.
        suffix: Suffix of the variant.
        reference: ``tag@digest`` of the newest release.
    """
    digest = latest_digest(f"{image}:latest{suffix}")
    if not digest or digest == reference.partition("@")[2]:
        return reference
    print(f"{image}:latest{suffix} was rebuilt after {reference.partition('@')[0]}")
    return f"latest{suffix}@{digest}"


def digest_in(body: str, reference: str) -> str:
    """Return the digest of one table row, or an empty string.

    The platform digest is the signed one that a pin uses. A row without a
    linux/amd64 digest gives the index digest.
    """
    for line in body.splitlines():
        if f"`{reference}`" in line:
            found = re.search(rf"linux/amd64 `({DIGEST})`", line) or re.search(f"({DIGEST})", line)
            return found.group(1) if found else ""
    return ""


def newest(image: str, suffix: str, items: list[dict[str, Any]], probe: Callable[[str], bool]) -> str:
    """Return ``tag@digest`` of the newest release that published the image."""
    for item in items:
        tag = f"{item['tag_name'].removeprefix('v')}{suffix}"
        digest = digest_in(item["body"] or "", f"{image}:{tag}")
        if digest:
            # A registry without access also answers "not found" for a newer tag.
            if not probe(f"{image}:{tag}"):
                raise ValueError(f"cannot read {image}:{tag}, so a newer image could be missed")
            return f"{tag}@{digest}"
        if probe(f"{image}:{tag}"):
            raise ValueError(f"release {item['tag_name']} published {image}:{tag}, and its notes have no digest")
    raise ValueError(f"no release lists a digest of {image} with the suffix '{suffix}'")


def wanted(text: str) -> dict[str, tuple[str, str]]:
    """Map each results_artifact to its image and suffix."""
    found: dict[str, tuple[str, str]] = {}
    for entry in json.loads(text):
        image, suffix = entry.get("release_image", ""), entry.get("tag_suffix", "")
        if bool(image) == bool(entry.get("image")):
            raise ValueError(f"an entry needs image or release_image, and not both: {entry}")
        if not image:
            continue
        if not IMAGE.fullmatch(image) or not SUFFIX.fullmatch(suffix):
            raise ValueError(f"release_image is a ghcr.io image without a tag: {image}{suffix}")
        if entry["results_artifact"] in found:
            raise ValueError(f"two entries use results_artifact {entry['results_artifact']}")
        found[entry["results_artifact"]] = (image, suffix)
    return found


def main() -> int:
    """Print each digest and write the map to GITHUB_OUTPUT."""
    try:
        entries = wanted(json.dumps(json.loads(os.environ["RESCANS"]) + json.loads(os.environ["POSTURE"])))
        items = releases(os.environ["REPOSITORY"])
        digests = {pair: newest_image(*pair, newest(*pair, items, is_published)) for pair in dict.fromkeys(entries.values())}
    except (KeyError, ValueError, subprocess.CalledProcessError) as error:
        print(f"::error::{error}")
        return 1
    for (image, _), reference in digests.items():
        print(f"{image}:{reference}")
    result = {name: digests[pair] for name, pair in entries.items()}
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"refs={json.dumps(result)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
