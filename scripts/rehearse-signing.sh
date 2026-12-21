#!/usr/bin/env bash
# Sign release files with a throwaway key and verify them. Nothing leaves the
# machine: no OIDC identity, and no transparency-log entry (REL-PUB-001).
#
# Usage: bash scripts/rehearse-signing.sh <folder>...
set -euo pipefail

COSIGN_IMAGE="ghcr.io/sigstore/cosign/cosign:v3.1.6@sha256:7d08ec40d6f6fd9ced81a498c367ee6d4dd90d73218f58a791f78661bdbef769"

# Docker Desktop shares the home directory and not /tmp.
work="$(mktemp -d "${RUNNER_TEMP:-${HOME}}/rehearsal.XXXXXX")"
trap 'rm -rf "${work}"' EXIT
mkdir "${work}/files"

shopt -s nullglob
count=0
for folder in "$@"; do
	for file in "${folder}"/*; do
		cp "${file}" "${work}/files/"
		count=$((count + 1))
	done
done
if ((count == 0)); then
	echo "::error::the release has no files to sign"
	exit 1
fi

run_cosign() {
	docker run --rm --network none --user "$(id -u):$(id -g)" --tmpfs /tmp:mode=1777 \
		--env HOME=/tmp --env COSIGN_PASSWORD= \
		--volume "${work}:/work" --workdir /work "${COSIGN_IMAGE}" "$@"
}

run_cosign generate-key-pair
for file in "${work}"/files/*; do
	name="files/$(basename "${file}")"
	run_cosign sign-blob --yes --key cosign.key --use-signing-config=false --tlog-upload=false \
		--bundle "${name}.sigstore.json" "${name}"
	run_cosign verify-blob --key cosign.pub --insecure-ignore-tlog=true \
		--bundle "${name}.sigstore.json" "${name}"
done
echo "${count} files signed and verified with a throwaway key"
