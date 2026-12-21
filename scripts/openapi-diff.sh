#!/usr/bin/env bash
# Fail when the revised OpenAPI document breaks the base document.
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

"${BIN}" breaking --fail-on ERR "${BASE}" "${REVISED}"
