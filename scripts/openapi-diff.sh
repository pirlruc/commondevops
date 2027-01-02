#!/usr/bin/env bash
# Fail when the revised OpenAPI document breaks the base document. A higher major
# version in info.version allows the break (APP-HTTP-004): the changes are listed
# and the script passes. OPENAPI_DIFF_BLOCKING=false lists them and passes too.
# oasdiff 1.42.0 is checksum-pinned (CI-039). An image tag was not published
# on GHCR for that version, so the check uses the release archive.
# BASE and REVISED are relative to the current directory. The helper and the
# downloaded tool live next to this script, which can be in another checkout.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${1:-}"
REVISED="${2:-}"
URL="${OASDIFF_URL:-https://github.com/oasdiff/oasdiff/releases/download/v1.42.0/oasdiff_1.42.0_linux_amd64.tar.gz}"
SUM="${OASDIFF_SHA256:-38e86350eac8a1cb6e0dfe2e87b0fee04ebb44f552e2db693ce7284cbaed9462}"
BIN="${OASDIFF:-}"

if [[ -z "${BASE}" || -z "${REVISED}" ]]; then
	echo "usage: openapi-diff.sh BASE REVISED" >&2
	exit 2
fi
if [[ ! -f "${REVISED}" ]]; then
	echo "error: ${REVISED} does not exist" >&2
	exit 1
fi
if [[ ! -f "${BASE}" ]]; then
	echo "note: base ${BASE} is missing; treating the document as new"
	exit 0
fi

if [[ -z "${BIN}" ]]; then
	archive="${ROOT}/.oasdiff/oasdiff.tar.gz"
	# shellcheck source=scripts/fetch-verified.sh
	source "${ROOT}/scripts/fetch-verified.sh"
	mkdir -p "${ROOT}/.oasdiff"
	if [[ ! -x "${ROOT}/.oasdiff/oasdiff" ]]; then
		fetch_verified "${URL}" "${archive}" "${SUM}"
		tar -xzf "${archive}" -C "${ROOT}/.oasdiff"
	fi
	BIN="${ROOT}/.oasdiff/oasdiff"
fi

# The major of info.version, or nothing when it is missing or not a version.
major_of() {
	python3 -I - "$1" <<'PY' || true
import re
import sys

import yaml

with open(sys.argv[1], encoding="utf-8") as handle:
    version = str(yaml.safe_load(handle)["info"]["version"])
found = re.fullmatch(r"v?(\d+)(\.\d+){0,2}([-+][A-Za-z][0-9A-Za-z.-]*)?", version)
print(found.group(1) if found else "")
PY
}

status=0
report="$("${BIN}" breaking --fail-on ERR "${BASE}" "${REVISED}")" || status=$?
printf '%s\n' "${report}"
# 1 is a breaking change. Every other status is an error of the tool.
if [[ "${status}" -ne 1 ]]; then
	exit "${status}"
fi
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
	printf '## Breaking changes in %s\n\n~~~\n%s\n~~~\n' "${REVISED}" "${report}" >>"${GITHUB_STEP_SUMMARY}"
fi
before="$(major_of "${BASE}")"
after="$(major_of "${REVISED}")"
if [[ -n "${before}" && -n "${after}" ]] && ((10#${after} > 10#${before})); then
	echo "::notice::the major version rose from ${before} to ${after}, so the breaking changes are allowed"
	exit 0
fi
if [[ "${OPENAPI_DIFF_BLOCKING:-true}" == "false" ]]; then
	echo "::warning::${REVISED} has breaking changes; blocking is false, so they do not fail the job"
	exit 0
fi
exit 1
