#!/usr/bin/env bash
# CI-068. Run TLC on every specs/*.tla that has a sibling .cfg.
# Pins match the statechart skill: tla2tools 1.7.4 and a digest-pinned JRE.
# SPECS is relative to the current directory. The jar and the helper live next
# to this script, which can be in another checkout.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SPECS="${1:-specs}"
JAR="${TLA_JAR:-${ROOT}/.tla/tla2tools.jar}"
URL="${TLA_URL:-https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar}"
SUM="${TLA_SHA256:-936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88}"
JRE="${TLA_JRE:-docker.io/library/eclipse-temurin:21-jre-noble@sha256:d8c4be3c3bfbb003cf84ce7ad32dd73533cee8f21bd8a0a1f9a38eaddcdfd443}"

no_model() {
	if [[ "${TLA_ALLOW_MISSING:-false}" == "true" ]]; then
		echo "note: $1; allow_missing is true"
		exit 0
	fi
	echo "error: $1" >&2
	exit 1
}

if [[ ! -d "${SPECS}" ]]; then
	no_model "${SPECS} does not exist"
fi
mapfile -t models < <(find "${SPECS}" -name '*.tla' -type f | sort)
if [[ "${#models[@]}" -eq 0 ]]; then
	no_model "no .tla files in ${SPECS}"
fi

# shellcheck source=scripts/fetch-verified.sh
source "${ROOT}/scripts/fetch-verified.sh"
mkdir -p "$(dirname "${JAR}")"
JAR="$(cd "$(dirname "${JAR}")" && pwd)/$(basename "${JAR}")"
if [[ ! -f "${JAR}" ]]; then
	fetch_verified "${URL}" "${JAR}" "${SUM}"
fi

for model in "${models[@]}"; do
	cfg="${model%.tla}.cfg"
	if [[ ! -f "${cfg}" ]]; then
		echo "error: ${model} has no ${cfg}" >&2
		exit 1
	fi
	echo "TLC ${model}"
	model_dir="$(cd "$(dirname "${model}")" && pwd)"
	docker run --rm \
		-v "${model_dir}:/work" \
		-v "${JAR}:/opt/tla2tools.jar:ro" \
		-w /work \
		"${JRE}" \
		java -cp /opt/tla2tools.jar tlc2.TLC -deadlock \
		-config "$(basename "${cfg}")" "$(basename "${model}")"
done
