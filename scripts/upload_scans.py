#!/usr/bin/env python3
"""Send the scan reports of a run to a findings server (CMN-SCANUPLOAD-001).

usage: upload_scans.py FOLDER --url https://... --product owner/repo

GitHub gives the job an identity token that lives for minutes, for the audience
``<url>/api/v2/reimport-scan/``. A gateway in front of DefectDojo checks it, so no
key of the server is stored in the caller. A Cloudflare Access service token is
sent too when ``CF_ACCESS_CLIENT_ID`` and ``CF_ACCESS_CLIENT_SECRET`` are set.

An address that does not answer gives a warning and exit 0, because the server is
off at times. A refused report fails. Headers and tokens never reach an argument
of a program or the log.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

ENDPOINT = "/api/v2/reimport-scan/"
MAX_BYTES = 20 * 1024 * 1024
# The file name picks the parser, so a name here is a format that the parser reads (CMN-SCANUPLOAD-002).
KINDS = {
    "grype.json": "Anchore Grype",
    "trivy.sarif": "SARIF",
    "gitleaks.json": "Gitleaks Scan",
    "semgrep.json": "Semgrep JSON Report",
    "zizmor.sarif": "SARIF",
    "pip-audit.json": "pip-audit Scan",
    "pip_audit.json": "pip-audit Scan",
    "bandit.json": "Bandit Scan",
    "mobsf.json": "Mobsfscan Scan",
    "dockle.json": "Dockle Scan",
}
# A CycloneDX SBOM has the name that its producer or the caller chose, so its ending counts.
SBOM_ENDINGS = (".cdx.json", "-cdx.json")
# Cloudflare answers with these when the tunnel or the server behind it is down. 0 is no answer.
OFFLINE = frozenset({0, 502, 503, 504, 520, 521, 522, 523, 524, 530})


@dataclass(frozen=True)
class Options:
    """The command line, read once."""

    folder: Path
    url: str
    product: str
    product_type: str
    engagement: str


def parse(argv: list[str]) -> Options:
    """Return the options of one run."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--url", required=True, help="https base address of the server")
    parser.add_argument("--product", required=True, help="product name, usually owner/repo")
    parser.add_argument("--product-type", default="Research and Development")
    parser.add_argument("--engagement", default="ci")
    space = parser.parse_args(argv)
    return Options(
        folder=Path(str(space.folder)),
        url=str(space.url).rstrip("/"),
        product=str(space.product),
        product_type=str(space.product_type),
        engagement=str(space.engagement),
    )


def scan_type(path: Path) -> str:
    """Return the DefectDojo name of a report, or an empty string for another file."""
    name = path.name.lower()
    if name == "results.json" and "kics" in path.parent.name.lower():
        return "KICS Scan"
    if name.endswith(SBOM_ENDINGS):
        return "CycloneDX Scan"
    return KINDS.get(name, "")


def reports(folder: Path) -> list[Path]:
    """Return every report below the folder, in a stable order."""
    return sorted(path for path in folder.rglob("*") if path.is_file() and scan_type(path))


def title(folder: Path, path: Path) -> str:
    """Return the test title: the path below the folder, so two artifacts never share one."""
    return path.relative_to(folder).as_posix()


def curl(url: str, headers: dict[str, str], *options: str) -> tuple[int, str]:
    """Send a request with curl, and return the HTTP status (0 without an answer) and the body.

    It speaks only HTTPS and follows no redirect, so no token goes to another host. The
    headers go in through standard input, because every process can read an argument.
    """
    done = subprocess.run(
        ["curl", "--silent", "--show-error", "--proto", "=https", "--max-time", "120"]
        + ["--write-out", "\n%{http_code}", "--header", "@-", *options, url],
        input="".join(f"{name}: {value}\n" for name, value in headers.items()),
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        return 0, done.stderr.strip()
    body, _, status = done.stdout.rpartition("\n")
    return int(status), body


def identity(audience: str) -> str:
    """Ask GitHub for a token of this job, valid only for this address."""
    request = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL", "")
    bearer = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "")
    if not request or not bearer:
        raise SystemExit("::error::the job has no identity token; grant id-token: write")
    url = request + "&audience=" + urllib.parse.quote(audience, safe="")
    status, body = curl(url, {"Authorization": f"Bearer {bearer}"})
    if status != 200:
        raise SystemExit(f"::error::GitHub gave no identity token ({status})")
    return str(json.loads(body)["value"])


def access_headers() -> dict[str, str]:
    """Return the Cloudflare Access headers, or none when the caller passed no service token."""
    client = os.environ.get("CF_ACCESS_CLIENT_ID", "")
    secret = os.environ.get("CF_ACCESS_CLIENT_SECRET", "")
    if bool(client) != bool(secret):
        raise SystemExit("::error::pass both cf_access_client_id and cf_access_client_secret, or neither")
    return {"CF-Access-Client-Id": client, "CF-Access-Client-Secret": secret} if client else {}


def upload(options: Options, token: str, path: Path) -> tuple[int, str]:
    """Send one report. DefectDojo closes the findings that are no longer in it."""
    fields = {
        "scan_type": scan_type(path),
        "product_name": options.product,
        "product_type_name": options.product_type,
        "engagement_name": options.engagement,
        "test_title": title(options.folder, path),
        "auto_create_context": "true",
        "close_old_findings": "true",
        "active": "true",
        "verified": "false",
    }
    headers = {"Authorization": f"Bearer {token}", **access_headers()}
    form = [part for name, value in fields.items() for part in ("--form-string", f"{name}={value}")]
    return curl(options.url + ENDPOINT, headers, *form, "--form", f'file=@"{path}"')


def problem(options: Options) -> tuple[int, str]:
    """Return the exit code and message when the run cannot start, or ``(0, "")``."""
    if not options.url.startswith("https://") or "?" in options.url or "#" in options.url:
        return 2, "::error::url must be an https base address without a query"
    if not options.folder.is_dir() or not reports(options.folder):
        return 1, f"::error::{options.folder} has no report; check the artifacts input"
    return 0, ""


def send(options: Options, token: str, path: Path) -> str:
    """Send one report and return ``sent``, ``refused`` or ``offline``."""
    name = title(options.folder, path)
    if path.stat().st_size > MAX_BYTES:
        print(f"::error::{name} is larger than the server accepts ({MAX_BYTES} bytes)")
        return "refused"
    status, answer = upload(options, token, path)
    if status in OFFLINE:
        print(f"::warning::the findings server did not answer, so no report was uploaded ({status or answer})")
        return "offline"
    if 200 <= status < 300:
        print(f"uploaded {name}")
        return "sent"
    print(f"::error::{name} was refused with {status}")
    return "refused"


def run(options: Options) -> int:
    """Upload every report. Return the exit code."""
    code, message = problem(options)
    if code:
        print(message)
        return code
    access_headers()
    token = identity(options.url + ENDPOINT)
    failed = 0
    for path in reports(options.folder):
        outcome = send(options, token, path)
        if outcome == "offline":
            break
        failed = failed or int(outcome == "refused")
    return failed


def main(argv: list[str] | None = None) -> int:
    """Run the upload from the command line."""
    return run(parse(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
