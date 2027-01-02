#!/bin/sh
# Local CI parity for commondevops (CI-008).
#
# run_ops_local.py executes the steps of devops-ci.yml and of the reusable
# workflows it calls, from this working tree. The steps, the paths, and the tool
# versions are those of CI, so this file has no copy of a gate. Tools are
# installed at their pinned version below ~/.cache/commondevops-local, not on the
# system. The run ends with the jobs that only CI can run.
#
# Usage:
#   sh scripts/check-ci-local.sh                    # every job
#   sh scripts/check-ci-local.sh --only docs lint   # parts of job names
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

uv venv -q --allow-existing .venv
uv pip install -q --python .venv/bin/python --require-hashes \
	-r scripts/requirements-test.txt \
	-r scripts/requirements-quality.txt

# CI has no job for this one: the generated agent files match their source.
echo "==> agent instructions"
.venv/bin/python .github/scaffold/scripts/render-agent-instructions.py --check --budget

# The scaffold is private, so CI cannot compare this copy (CMN-LEAKLOGIN-001).
echo "==> contract_lock.py is the copy of the scaffold"
sed '2d' scripts/contract_lock.py | cmp - .github/scaffold/scripts/contract_lock.py

# CI compares the pins with the locks (test_image_locks.py). This resolves them.
echo "==> image locks"
uv lock -q --check --project docker/ci-lint
uv lock -q --check --project docker/ci-iac

exec .venv/bin/python scripts/run_ops_local.py .github/workflows/devops-ci.yml "$@"
