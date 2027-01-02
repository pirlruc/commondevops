#!/bin/sh
# One test run for CI and for check-ci-local.sh (CI-008). Every scripts/test_*.py
# file runs. Each module in COVERED keeps the 95% branch floor (PY-TEST-002).
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
cd "${SCRIPT_DIR}/.."

PYTHON="${PYTHON:-python3}"

COVERED="
newest_release_digest
actions_expr
actions_render
actions_tokens
caller_harness
check_artifact_retention
check_code_scanning_alerts
check_concurrency_groups
check_count_floor
check_doc_hygiene
check_done_open
check_fleet_liveness
check_hash_locks
check_ignore_horizon
ignore_entries
check_local_coverage
check_nested_pins
check_rescan_parity
check_release_digests
check_schedule_liveness
check_secret_leak
check_suppressions
check_tenant_outsider
check_threshold_drift
check_vendored_copies
check_workflow_jobs
check_workflow_permissions
concurrency_texts
config_lint
contract_lock
cron_schedule
dependency_licenses
deviation_reminder
upload_scans
backup_stores
restore_check
check_caller_sbom
check_eol
eol_table
tracking_issues
doc_links.check
doc_links.dest
doc_links.fences
doc_links.parse
doc_links.root
doc_links.scan
doc_links.title
issues_sync.deviation_check
license_gate
migration_roundtrip
mock_api
ops_local_action
ops_local_checkout
ops_local_job
ops_local_plan
ops_local_rules
ops_local_tree
ops_local_wait
release_files
release_verify
report_main_health
run_ops_local
suppression_diff
suppression_gates
suppression_markers
suppression_parse
suppression_patterns
suppression_rules
tag_glob
tenant_proof
tenant_seeds
version_preflight
workflow_result_names
workflow_skip_needs
"

set --
for module in ${COVERED}; do
	set -- "$@" "--cov=${module}"
done

PYTHONPATH=scripts "${PYTHON}" -m pytest scripts/test_*.py \
	"$@" --cov-branch --cov-report=term-missing:skip-covered --cov-fail-under=95
