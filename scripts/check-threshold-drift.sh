#!/bin/sh
# Compare the vendored thresholds of this repository with the pinned pack.
# license_allow_list and vuln_fail_on_severity are commondevops extensions of
# the supply-chain pack. devops-ci.yml passes the same two keys.
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"

"${PYTHON:-python3}" "${SCRIPT_DIR}/check_threshold_drift.py" "${SCRIPT_DIR}/.." \
	--extra "license_allow_list vuln_fail_on_severity"
