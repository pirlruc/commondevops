#!/bin/sh
# Local CI parity for commondevops (CI-008).
# POSIX sh. The default ci-lint image is Debian 6.8.0, which has bash.
#
# Host PATH tools preferred; missing tools deferred to check-ci-docker.sh.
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

queue_docker() {
	name="$1"
	echo "→ ${name} missing on host; queue Docker"
	DOCKER_STEPS="${DOCKER_STEPS} ${name}"
	MISSING="${MISSING} ${name}"
}

run_or_queue() {
	name="$1"
	echo "==> ${name}"
	if command -v "${name}" >/dev/null 2>&1; then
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

echo "==> doc hygiene tests"
uv venv --allow-existing "${ROOT}/.venv"
uv pip install --python "${ROOT}/.venv/bin/python" --require-hashes \
	-r scripts/requirements-test.txt \
	-r scripts/requirements-quality.txt
PYTHONPATH=scripts "${ROOT}/.venv/bin/pytest" \
	scripts/test_check_doc_hygiene.py \
	scripts/test_check_suppressions.py \
	scripts/test_check_suppressions_diff.py \
	scripts/test_check_suppressions_markers.py \
	scripts/test_check_suppressions_rules.py \
	scripts/test_check_ignore_horizon.py \
	scripts/test_check_concurrency_groups.py \
	scripts/test_cron_schedule.py \
	scripts/test_check_schedule_liveness.py \
	scripts/test_check_schedule_liveness_http.py \
	scripts/test_check_workflow_permissions.py \
	scripts/test_check_workflow_permissions_cli.py \
	scripts/test_doc_links.py \
	scripts/test_doc_links_root.py \
	scripts/test_lint_doc_links_cli.py \
	--cov=check_doc_hygiene \
	--cov=check_suppressions \
	--cov=suppression_patterns \
	--cov=suppression_markers \
	--cov=suppression_parse \
	--cov=suppression_diff \
	--cov=suppression_rules \
	--cov=suppression_gates \
	--cov=check_ignore_horizon \
	--cov=check_concurrency_groups \
	--cov=cron_schedule \
	--cov=check_schedule_liveness \
	--cov=check_workflow_permissions \
	--cov=doc_links_fences \
	--cov=doc_links_parse \
	--cov=doc_links_root \
	--cov-branch --cov-fail-under=95

echo "==> python profile gate (PY-CPLX-001, PY-CPLX-002, PY-DOC-001)"
PYTHON="${ROOT}/.venv/bin/python" sh scripts/check-python-profile.sh

echo "==> concurrency groups (CI-058)"
python3 scripts/check_concurrency_groups.py .github/workflows

echo "==> workflow permissions (CI-025)"
"${ROOT}/.venv/bin/python" scripts/check_workflow_permissions.py .github/workflows

echo "==> scanner ignore horizon (DOCKER-SEC-001)"
python3 scripts/check_ignore_horizon.py .

echo "==> license_gate dry-run (no SBOM → skip with exit 0)"
python3 scripts/license_gate.py

echo "==> submodule pins"
sh scripts/check-submodule-pins.sh

echo "==> threshold drift"
sh scripts/check-threshold-drift.sh

if [ -n "${DOCKER_STEPS}" ]; then
	if [ "${USE_DOCKER}" = "1" ]; then
		# shellcheck disable=SC2086
		COMMONDEVOPS_DOCKER_STEPS="${DOCKER_STEPS}" sh "${SCRIPT_DIR}/check-ci-docker.sh"
	else
		echo "error: --no-docker set but tools missing on host:${MISSING}" >&2
		exit 1
	fi
fi

echo "Local CI parity finished. Host tools:${EXECUTED:- none}"
