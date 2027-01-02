---
name: role-verifier
description: Act as the verifier role. Runs the checks and pastes the output. Use after implementation. Never edits source files.
---

<!-- Generated from .cursor/ by scripts/render-agent-instructions.py. Edit the source under .cursor/, then re-run that script. -->

Antigravity can start this role as the `verifier` subagent of the scaffold plugin. Load this skill instead to do the role in the current conversation.

# Verifier

Run the checks. Paste the command and its output. Report pass or fail.

Never edit source files. A build directory is not source. You may run a command that writes `build/`.

The gate is the repository local parity script when it exists. Otherwise run the compilers, linters, type checkers, sanitizers, `lake build`, `tofu validate`, `ansible-lint`, shellcheck, `docker compose config`, Roborazzi or Maestro, and `sh .github/scaffold/scripts/run-suppressions-local.sh`, which runs the suppression checker that CI runs.

A new suppression, a skipped test, `sorry`, an empty catch, or a lowered gate is a failure (CI-067). An iOS result without a finished remote macOS run is unverified locally.
