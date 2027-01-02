#!/usr/bin/env bash
# CI-054. Retry a transport failure. A checksum mismatch is not retried.
# Source this file. It does not install tools.
set -euo pipefail

verify_sha256() {
	local file="$1"
	local expected="$2"
	local actual
	actual="$(sha256sum "${file}" | awk '{print $1}')"
	if [[ "${actual}" != "${expected}" ]]; then
		echo "error: SHA256 mismatch for ${file}" >&2
		echo "  expected: ${expected}" >&2
		echo "  actual:   ${actual}" >&2
		return 1
	fi
}

# The CI images have Python and no curl.
download() {
	if command -v curl >/dev/null 2>&1; then
		curl --proto '=https' --connect-timeout 15 --max-time 300 --retry 2 --retry-delay 2 --retry-all-errors --fail --silent --show-error --location --output "$2" "$1"
	else
		python3 -c 'import sys, urllib.request
url, target = sys.argv[1:3]
refused = "error: only https:// URLs are downloaded: " + url
if not url.startswith("https://"):
    sys.exit(refused)
with urllib.request.urlopen(url, timeout=60) as answer:
    # A redirect can leave https. read() without a size fails on a cut transfer.
    if not answer.geturl().startswith("https://"):
        sys.exit(refused)
    data = answer.read()
with open(target, "wb") as out:
    out.write(data)' "$1" "$2"
	fi
}

# A transport failure is retried. A checksum mismatch is not: the bytes are wrong.
fetch_verified() {
	local url="$1"
	local dest="$2"
	local expected="$3"
	local attempt
	for attempt in 1 2 3; do
		if download "${url}" "${dest}"; then
			if verify_sha256 "${dest}" "${expected}"; then
				return 0
			fi
			echo "error: checksum mismatch is not a transport failure; not retrying ${url}" >&2
			rm -f "${dest}"
			return 1
		fi
		echo "error: download failed (attempt ${attempt}) for ${url}" >&2
		rm -f "${dest}"
		sleep $((attempt * 2))
	done
	echo "error: download failed after 3 attempts: ${url}" >&2
	return 1
}

export -f verify_sha256
export -f download
export -f fetch_verified
