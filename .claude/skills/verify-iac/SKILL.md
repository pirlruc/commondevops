---
name: verify-iac
description: Verify OpenTofu, Ansible, shell, and image changes before any apply.
---

<!-- Generated from .cursor/ by scripts/render-agent-instructions.py. Edit the source under .cursor/, then re-run that script. -->

# Verify infrastructure

Run the checks that apply to the files in the slice. Paste each command and its output.

- `tofu fmt -check` and `tofu validate` (TOFU-LINT-001, TOFU-LINT-002).
- `tofu plan -out` and read the plan. A stateful destroy without a `moved` block fails (TOFU-TEST-004).
- `ansible-playbook --check --diff` before any mutating run (ANSIBLE-TEST-003).
- `shellcheck` on changed shell (SHELL-LINT-001).
- `hadolint` on changed Dockerfiles (DOCKER-LINT-001).
- `dockle` on a published image. FATAL fails. WARN is advisory (DOCKER-LINT-005).
- KICS on the HCL or Dockerfile tree.

Do not apply and do not run a mutating play.

## Anti-silencing

Review `git diff` for a weakened assertion. Then run:

```sh
sh .github/scaffold/scripts/run-suppressions-local.sh
```

It runs the checker that the suppression-diff job runs: the one at the commondevops pin with `pinned_script: true`, else the vendored copy (GS-VERIFYPIN-001). The local parity script runs it too.

Paste both outputs (CI-067).
