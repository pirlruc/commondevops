#!/bin/sh
# Local CI parity for commondevops (CI-008).
# POSIX sh. check-ci-docker.sh names the default ci-lint image.
#
# Host PATH tools at the pinned version preferred; the rest run in check-ci-docker.sh.
# Step bodies live in ci-steps.sh (shared with the Docker path).
#
# Resolution table (host → Docker fallback via ci-lint):
# | Tool       | Host preferred | Docker fallback                         |
# |------------|----------------|-----------------------------------------|
# | actionlint | actionlint     | ci-lint:alpine-local (or COMMONDEVOPS_CI_IMAGE) |
# | shellcheck | shellcheck     | ci-lint:alpine-local                    |
# | hadolint   | hadolint       | ci-lint:alpine-local                    |
# | zizmor     | zizmor         | ci-lint:alpine-local                    |
# | yamllint   | yamllint       | ci-lint:alpine-local                    |
#
# Usage:
#   sh scripts/check-ci-local.sh
#   sh scripts/check-ci-local.sh --no-docker
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${ROOT}"

# shellcheck source=scripts/ci-steps.sh
. "${SCRIPT_DIR}/ci-steps.sh"

USE_DOCKER=1
for arg in "$@"; do
	if [ "${arg}" = "--no-docker" ]; then
		USE_DOCKER=0
	fi
done

DOCKER_STEPS=""
EXECUTED=""
MISSING=""

# A host tool counts only at the version that install-common-tools.sh pins. An
# older one passes here and fails in CI (CI-008). actionlint runs shellcheck.
pinned_version() {
	sed -n "s/^$1_VERSION=.*:-\([0-9.]*\)}.*/\1/p" "scripts/install-common-tools.sh"
}
host_matches() {
	command -v "$1" >/dev/null 2>&1 || return 1
	case "$1" in
	actionlint) actionlint -version | head -n 1 | grep -qx "$(pinned_version ACTIONLINT)" && host_matches shellcheck ;;
	shellcheck) shellcheck --version | grep -qx "version: $(pinned_version SHELLCHECK)" ;;
	hadolint) hadolint --version | grep -q " $(pinned_version HADOLINT)\$" ;;
	*) return 0 ;;
	esac
}
queue_docker() {
	name="$1"
	echo "→ ${name} is not on the host at the pinned version; queue Docker"
	DOCKER_STEPS="${DOCKER_STEPS} ${name}"
	MISSING="${MISSING} ${name}"
}

run_or_queue() {
	name="$1"
	echo "==> ${name}"
	if host_matches "${name}"; then
		echo "→ ${name} (host)"
		dispatch_ci_step "${name}"
		EXECUTED="${EXECUTED} ${name}"
		return 0
	fi
	queue_docker "${name}"
}

run_or_queue actionlint
run_or_queue shellcheck
run_or_queue hadolint
run_or_queue zizmor
run_or_queue yamllint

echo "==> script tests (PY-TEST-002)"
uv venv --allow-existing "${ROOT}/.venv"
uv pip install --python "${ROOT}/.venv/bin/python" --require-hashes \
	-r scripts/requirements-test.txt \
	-r scripts/requirements-quality.txt
PYTHON="${ROOT}/.venv/bin/python" sh scripts/run-script-tests.sh

echo "==> python profile gate (PY-CPLX-001, PY-CPLX-002, PY-DOC-001)"
PYTHON="${ROOT}/.venv/bin/python" sh scripts/check-python-profile.sh

echo "==> concurrency groups (CI-058)"
python3 scripts/check_concurrency_groups.py .github/workflows

echo "==> workflow permissions (CI-025)"
"${ROOT}/.venv/bin/python" scripts/check_workflow_permissions.py .github/workflows

echo "==> workflow jobs (CI-034, CI-071)"
"${ROOT}/.venv/bin/python" scripts/check_workflow_jobs.py .github/workflows

echo "==> markdown links (DOC-LINT-001)"
python3 scripts/lint-doc-links.py --root .

echo "==> scanner ignore horizon (DOCKER-SEC-001)"
python3 scripts/check_ignore_horizon.py .

echo "==> suppression diff (CI-067)"
BASE_REF="${COMMONDEVOPS_BASE_REF:-origin/main}"
if git rev-parse --verify --quiet "${BASE_REF}^{commit}" >/dev/null; then
	python3 scripts/check_suppressions.py --base "${BASE_REF}"
else
	echo "error: ${BASE_REF} is missing. Run git fetch, or set COMMONDEVOPS_BASE_REF." >&2
	exit 1
fi

echo "==> license_gate dry-run (no SBOM → skip with exit 0)"
python3 scripts/license_gate.py

echo "==> issues manifest"
"${ROOT}/.venv/bin/python" scripts/issues-sync.py --yaml docs/issues.yml --validate-only

echo "==> agent instructions"
"${ROOT}/.venv/bin/python" .github/scaffold/scripts/render-agent-instructions.py --check --budget

echo "==> submodule pins"
sh scripts/check-submodule-pins.sh

echo "==> published image pins (CI-062)"
if command -v gh >/dev/null 2>&1; then
	python3 scripts/check_release_digests.py .
else
	echo "note: gh is not on PATH. CI runs this check."
fi

echo "==> threshold drift"
sh scripts/check-threshold-drift.sh

if [ -n "${DOCKER_STEPS}" ]; then
	if [ "${USE_DOCKER}" = "1" ]; then
		# shellcheck disable=SC2086
		COMMONDEVOPS_DOCKER_STEPS="${DOCKER_STEPS}" sh "${SCRIPT_DIR}/check-ci-docker.sh"
	else
		echo "error: --no-docker set but tools missing on the host at the pinned version:${MISSING}" >&2
		exit 1
	fi
fi

echo "Local CI parity finished. Host tools:${EXECUTED:- none}"
