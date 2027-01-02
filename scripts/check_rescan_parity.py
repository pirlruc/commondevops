#!/usr/bin/env python3
"""Check that a scheduled rescan judges an image by the rules of its build (CI-047).

A scheduled rescan of a published image exists to find what changed over time,
such as a new advisory. When its dockle exemptions or its Trivy ignore file
differ from those of the build that published the image, the rescan fails on
rules instead of news, or passes what the build would have failed.

The build is a job that calls ``container-image-pipeline.yml`` with
``image_name``, or ``container-build.yml`` directly with a literal
``image_name``. When one image has both, the pipeline build counts. A rescan is an entry of the ``rescans`` JSON input of a job
(the security orchestrator). An entry is matched to a build by the last path
segment of its ``release_image`` or ``image``. For each match, the entry's
``ignorefile`` must equal the build's, and when the entry sets ``run_dockle``,
its ``dockle_ignore`` and ``dockle_accept_files`` must hold the same names as
the build's. A run that compares nothing fails (CI-035).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PIPELINE = "container-image-pipeline.yml"
DIRECT_BUILD = "container-build.yml"
DOCKLE_KEYS: tuple[str, ...] = ("dockle_ignore", "dockle_accept_files")


@dataclass(frozen=True)
class Build:
    """Scan rules that one image build applies.

    Attributes:
        path (str): Workflow file of the build.
        ignorefile (str): Trivy ignore file, or an empty string.
        dockle (dict[str, frozenset[str]]): Names per dockle key.
        direct (bool): The job calls ``container-build.yml`` and not the pipeline.
    """

    path: str
    ignorefile: str
    dockle: dict[str, frozenset[str]]
    direct: bool = False


@dataclass(frozen=True)
class Rescan:
    """One rescan entry and where it was written.

    Attributes:
        path (str): Workflow file that holds the entry.
        image (str): Image name: the last path segment of the reference.
        entry (dict[str, Any]): The parsed entry.
    """

    path: str
    image: str
    entry: dict[str, Any]


def names(value: object) -> frozenset[str]:
    """Split a space-separated input into a set of names.

    Args:
        value (object): The input value; ``None`` counts as empty.

    Returns:
        frozenset[str]: The names.
    """
    return frozenset(str(value or "").split())


def image_name(reference: str) -> str:
    """Return the repository name of an image reference.

    Args:
        reference (str): For example ``ghcr.io/o/ci-lint:1.0@sha256:...``.

    Returns:
        str: For example ``ci-lint``.
    """
    without_digest = reference.split("@", 1)[0]
    last = without_digest.rsplit("/", 1)[-1]
    return last.split(":", 1)[0]


def _jobs(document: object) -> list[dict[str, Any]]:
    """Return the job mappings of a parsed workflow.

    Args:
        document (object): The parsed YAML document.

    Returns:
        list[dict[str, Any]]: Jobs that are mappings.
    """
    if not isinstance(document, dict):
        return []
    jobs = document.get("jobs")
    if not isinstance(jobs, dict):
        return []
    return [job for job in jobs.values() if isinstance(job, dict)]


def _with(job: dict[str, Any]) -> dict[str, Any]:
    """Return the ``with`` mapping of a job, or an empty one.

    Args:
        job (dict[str, Any]): A job mapping.

    Returns:
        dict[str, Any]: Its inputs.
    """
    inputs = job.get("with")
    return inputs if isinstance(inputs, dict) else {}


def _built_image(job: dict[str, Any]) -> tuple[str, bool]:
    """Return the image that a job builds, and whether it calls the build directly.

    A direct call takes a tag in ``image_name``. An expression there is the inner
    call of a pipeline, whose name and rules are inputs of its caller.

    Args:
        job (dict[str, Any]): A job mapping.

    Returns:
        tuple[str, bool]: The image name, or an empty string for another job.
    """
    workflow = str(job.get("uses", "")).split("@", 1)[0].rsplit("/", 1)[-1]
    name = str(_with(job).get("image_name") or "")
    if workflow == PIPELINE:
        return name, False
    if workflow == DIRECT_BUILD and "${{" not in name:
        return image_name(name), True
    return "", False


def _add(builds: dict[str, Build], name: str, build: Build) -> None:
    """Keep a build of an image, unless it would replace a pipeline build with a direct one."""
    if not build.direct or name not in builds or builds[name].direct:
        builds[name] = build


def builds_of(path: str, document: object) -> dict[str, Build]:
    """Collect the image builds of one workflow.

    Args:
        path (str): Workflow file name, for messages.
        document (object): The parsed workflow.

    Returns:
        dict[str, Build]: Builds keyed by image name.
    """
    found: dict[str, Build] = {}
    for job in _jobs(document):
        name, direct = _built_image(job)
        if not name:
            continue
        inputs = _with(job)
        build = Build(
            path=path,
            ignorefile=str(inputs.get("ignorefile") or ""),
            dockle={key: names(inputs.get(key)) for key in DOCKLE_KEYS},
            direct=direct,
        )
        _add(found, name, build)
    return found


def _entries(path: str, text: object) -> tuple[list[Any], str | None]:
    """Parse one ``rescans`` input.

    Args:
        path (str): Workflow file name, for messages.
        text (object): The input value.

    Returns:
        tuple[list[Any], str | None]: The entries, or an error.
    """
    try:
        entries = json.loads(str(text))
    except json.JSONDecodeError as exc:
        return [], f"{path}: rescans is not JSON ({exc.msg})"
    if not isinstance(entries, list):
        return [], f"{path}: rescans is not a JSON array"
    return entries, None


def _reference(entry: object) -> str:
    """Return the image reference of an entry, or an empty string.

    Args:
        entry (object): One rescans entry.

    Returns:
        str: ``release_image`` or ``image``.
    """
    if not isinstance(entry, dict):
        return ""
    return str(entry.get("release_image") or entry.get("image") or "")


def rescans_of(path: str, document: object) -> tuple[list[Rescan], list[str]]:
    """Collect the rescan entries of one workflow.

    Args:
        path (str): Workflow file name, for messages.
        document (object): The parsed workflow.

    Returns:
        tuple[list[Rescan], list[str]]: The entries, and errors for input
        that is not a JSON array of objects naming an image.
    """
    found: list[Rescan] = []
    errors: list[str] = []
    for job in _jobs(document):
        text = _with(job).get("rescans")
        if text is None:
            continue
        entries, error = _entries(path, text)
        errors.extend([error] if error else [])
        for entry in entries:
            reference = _reference(entry)
            if not reference:
                errors.append(f"{path}: a rescans entry names no release_image or image")
                continue
            found.append(Rescan(path=path, image=image_name(reference), entry=entry))
    return found, errors


def _dockle_problems(where: str, rescan: Rescan, build: Build) -> list[str]:
    """Compare the dockle names of an entry with those of its build.

    Args:
        where (str): Message prefix naming the entry.
        rescan (Rescan): The entry.
        build (Build): The build of the same image.

    Returns:
        list[str]: One message per key that differs.
    """
    problems: list[str] = []
    for key in DOCKLE_KEYS:
        have = names(rescan.entry.get(key))
        want = build.dockle[key]
        if have != want:
            missing = " ".join(sorted(want - have)) or "-"
            extra = " ".join(sorted(have - want)) or "-"
            problems.append(f"{where}: {key} differs from the build in {build.path} (missing: {missing}; extra: {extra})")
    return problems


def compare(rescan: Rescan, build: Build) -> list[str]:
    """Compare one rescan entry with the build of its image.

    Args:
        rescan (Rescan): The entry.
        build (Build): The build of the same image.

    Returns:
        list[str]: One message per difference.
    """
    suffix = str(rescan.entry.get("tag_suffix") or "")
    where = f"{rescan.path}: rescan of {rescan.image}{suffix}"
    problems: list[str] = []
    ignorefile = str(rescan.entry.get("ignorefile") or "")
    if ignorefile != build.ignorefile:
        problems.append(f"{where} uses ignorefile '{ignorefile}', the build in {build.path} uses '{build.ignorefile}'")
    if rescan.entry.get("run_dockle") is True:
        problems.extend(_dockle_problems(where, rescan, build))
    return problems


def _uses_expression(build: Build) -> bool:
    """Tell whether a build sets a scan rule with an expression.

    Args:
        build (Build): The build.

    Returns:
        bool: True when a rule holds ``${{``.
    """
    values = [build.ignorefile, *(item for value in build.dockle.values() for item in value)]
    return any("${{" in value for value in values)


def _collect(documents: dict[str, object]) -> tuple[dict[str, Build], list[Rescan], list[str]]:
    """Collect the builds, the rescan entries and the read errors of all files.

    Args:
        documents (dict[str, object]): Parsed workflows keyed by file name.

    Returns:
        tuple[dict[str, Build], list[Rescan], list[str]]: Builds by image,
        entries, and errors.
    """
    builds: dict[str, Build] = {}
    rescans: list[Rescan] = []
    errors: list[str] = []
    for path, document in documents.items():
        for name, build in builds_of(path, document).items():
            _add(builds, name, build)
        found, problems = rescans_of(path, document)
        rescans.extend(found)
        errors.extend(problems)
    return builds, rescans, errors


def check(documents: dict[str, object]) -> tuple[list[str], int]:
    """Check every rescan entry against the builds of the same files.

    Args:
        documents (dict[str, object]): Parsed workflows keyed by file name.

    Returns:
        tuple[list[str], int]: Problems, and the number of entries compared.
    """
    builds, rescans, problems = _collect(documents)
    problems.extend(
        f"{build.path}: the build sets a scan rule with an expression, which cannot be compared"
        for build in builds.values()
        if _uses_expression(build)
    )
    compared = 0
    for rescan in rescans:
        build = builds.get(rescan.image)
        if build is None:
            print(f"::notice::{rescan.path}: {rescan.image} is not built here, so its rescan was not compared")
            continue
        compared += 1
        problems.extend(compare(rescan, build))
    return problems, compared


def load(directory: Path) -> dict[str, object]:
    """Parse every workflow file directly under a directory.

    Args:
        directory (Path): The workflows directory.

    Returns:
        dict[str, object]: Parsed documents keyed by file name.

    Raises:
        yaml.YAMLError: When a file is not valid YAML.
    """
    files = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in {".yml", ".yaml"})
    return {str(p): yaml.safe_load(p.read_text(encoding="utf-8")) for p in files}


def main(argv: list[str] | None = None) -> int:
    """Run the check and print one annotation per problem.

    Args:
        argv (list[str] | None): Arguments; defaults to ``sys.argv``.

    Returns:
        int: 0 when every entry matches its build, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workflows", nargs="?", default=".github/workflows", type=Path)
    args = parser.parse_args(argv)
    if not args.workflows.is_dir():
        print(f"::error::{args.workflows} is not a directory")
        return 1
    try:
        documents = load(args.workflows)
    except yaml.YAMLError as exc:
        print(f"::error::failed to parse a workflow: {exc}")
        return 1
    problems, compared = check(documents)
    for problem in problems:
        print(f"::error::{problem} (CI-047)")
    if problems:
        return 1
    if compared == 0:
        print("::error::no rescan entry was compared with a build in this repository (CI-035)")
        return 1
    print(f"rescan parity: {compared} entries match their builds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
