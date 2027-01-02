#!/usr/bin/env bash
# Read a threshold key from a YAML profile (vendored or guardrails submodule).
# CI-022 / CI-035: missing file, missing key, or empty value fails closed.
set -euo pipefail
KEY="${1:?threshold key required}"
FILE="${2:-scripts/supply-chain.profile.thresholds.yml}"
if [[ ! -f "${FILE}" ]]; then
	echo "Missing ${FILE}; vendor or pass an explicit thresholds path." >&2
	exit 1
fi
LINE="$(grep -E "^${KEY}:" "${FILE}" | head -1 || true)"
if [[ -z "${LINE}" ]]; then
	echo "missing threshold key '${KEY}' in ${FILE}" >&2
	exit 1
fi
# The value is what follows the key, without an unquoted trailing comment and
# without the quotes around a quoted value.
VALUE="${LINE#*:}"
VALUE="${VALUE%$'\r'}"
VALUE="${VALUE#"${VALUE%%[![:space:]]*}"}"
double='^"([^"]*)"[[:space:]]*(#.*)?$'
single="^'([^']*)'[[:space:]]*(#.*)?\$"
comment='(^|[[:space:]])#.*$'
if [[ "${VALUE}" =~ ${double} || "${VALUE}" =~ ${single} ]]; then
	VALUE="${BASH_REMATCH[1]}"
elif [[ "${VALUE}" == [\"\']* ]]; then
	echo "unreadable quoted value of '${KEY}' in ${FILE}" >&2
	exit 1
else
	if [[ "${VALUE}" =~ ${comment} ]]; then
		VALUE="${VALUE%"${BASH_REMATCH[0]}"}"
	fi
	VALUE="${VALUE%"${VALUE##*[![:space:]]}"}"
fi
if [[ -z "${VALUE}" ]]; then
	echo "empty threshold key '${KEY}' in ${FILE}" >&2
	exit 1
fi
printf '%s\n' "${VALUE}"
