# Changelog

All notable changes to this repository are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added

- The `ci-lint`, `ci-iac` and `ci-supply-chain` publishes leave Docker Hub out, with a notice, when its secrets are not set or the variable `DOCKERHUB_PUBLISH` is `false`, as the Hub Overview push already does. With the secrets set, Docker Hub is published as before. The builds still log in to `dhi.io` with the same secrets for their base images (REL-PUB-002, CMN-NJORD-001-T3).

### Changed

- Every containerdevops pin moves from 6.27.0 to 6.28.0 (`46242787982d0d0ada255945672c7884c1480dfc`). In the three image publishes a failed cosign signature, attestation, provenance or platform check now fails the job (CI-070, CMN-NJORD-001-T3).

### Fixed

- `caller_harness.py local` judges each call, not each job line: a call failed when any of its jobs did, as the verdict job of the `push` mode sees it (CI-035, CMN-HARNESSLOCAL-001).

## [6.36.1] - 2027-01-02

The reusables default to the ci-lint and ci-supply-chain 6.36.0 images that
v6.36.0 published. No image is republished.

### Changed

- `common-infra-lint`, `common-secrets-sast`, `ops-repo-ci` and `devops-security-orchestrator` default to `ci-lint` 6.36.0 (debian, linux/amd64 `sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4`); `common-supply-chain` and `devops-security-orchestrator` to `ci-supply-chain` 6.36.0-debian (linux/amd64 `sha256:836652a9c09f03b20b52b5d0f341da2c58ae77ebc9169ad23d3208b56d81369f`). The image pages name the 6.36.0 digests (REL-PUB-005).

## [6.36.0] - 2027-01-02

The licence changes from MIT to Apache-2.0, and the ci-lint, ci-iac and
ci-supply-chain images are rebuilt.

Callers that move to this release:

- `common-required-jobs` is found by the workflow it calls, so an aggregate under any job name must need every other job, `upload-scans` and `doc-links-live` included (CI-044, CMN-REQNAME-001).
- `common-policy` checks the release tag filter by default (`run_tag_format: true`); a glob such as `*` that also matches `v1.2.3` fails (REL-VER-004, CMN-TAGGLOB-001).
- `common-scaffold-verify` can fail on an issue that the manifest does not own (`orphans: fail`; the default warns) (CMN-ORPHAN-001).
- A shared check with `blocking: false` now warns that it does not block; the next major release defaults `blocking` to true (CMN-BLOCKDEF-001).
- `common-dependency-review` passes its deny list to its own comparison, not to the action: each licence form is denied by its own name, `X WITH <exception>` is denied by `X`, and an entry that is no licence id fails.

### Added

- Apache-2.0 `LICENSE` and `NOTICE`; the OCI licence label of the images and the image pages follow (CMN-NJORD-001-T1).
- Every reusable Linux job takes `runs_on`, a JSON string that defaults to `"ubuntu-24.04"` (CI-018, CMN-NJORD-001-T2).
- `common-guardrails-report`: sends the guardrail deviations of a release to Forseti with the job's identity token; `cf_access_client_id` and `cf_access_client_secret` pass a Cloudflare Access service token through (REL-PUB-007, CMN-REPORT-001).
- `common-main-health` keeps one issue open while a workflow fails on the default branch, and `common-green-main` holds a release until the default branch is green at its commit (CI-084, REL-PUB-001, CMN-MAINHEALTH-001).
- `schedule-liveness.yml` checks every day that the scheduled workflows of this repository ran, with `--strict`, and keeps one tracking issue (CI-072, CMN-SCHEDLIVE-001).
- `common-scan-upload` sends the zizmor, pip-audit, bandit, mobsfscan and dockle reports and every CycloneDX SBOM named `*.cdx.json` or `*-cdx.json`; `common-infra-lint` saves `zizmor.sarif` as `common-infra-lint-results`; this repository sends its own scans and the rescans of its published images (CI-071, CMN-SCANUPLOAD-002).
- `common-supply-chain`: `license_own_package` leaves the caller's own package out of the licence deny list, by exact name (SC-LIC-004, CMN-OWNPKG-001).
- `common-doc-verify`: `scaffold_token` checks out a private `.github/scaffold` (CMN-PRIVSUB-001).
- `common-token-audit` audits a `packages_token` and a `release_token` (CMN-PKGTOKEN-001).
- `common-openapi-diff` accepts a breaking change when `info.version` rises a major version (APP-HTTP-004, CMN-OASMAJOR-001).
- The rescan parity check also reads a build job that calls `container-build.yml` directly.
- `common-doc-verify` and `ops-repo-ci`: `run_dependabot_policy` runs `check-dependabot-from.py` and `dependabot_registries.py` of the caller (`scripts/`, or the `.github/scaffold` checkout) on `.github/dependabot.yml`, so an ignore without a review date, an entry without its own cooldown, or an entry without a git registry next to a submodule fails the job (SC-DEP-001, SC-DEP-003, SC-DEP-005, SC-DEP-006, CMN-AUDIT22-001-T13). It is off by default; the next major release defaults it to true.
- `ops-repo-ci`: the optional secret `scaffold_token` (contents read on github-scaffold) reaches the doc lint and `check_vendored_copies`. Without it the vendored-copies check uses the job token, which cannot read a private source.
- Caller harness: a pair can name an `actor` and `open_issues`, which a local run applies with `run_ops_local.py --actor` and a stand-in `gh`; a push leaves such calls out.
- Caller harness: calls of `common-doc-verify` and `common-policy` as `dependabot[bot]` without secrets (CMN-BOTCHECKS-001).
- Caller harness: calls of `common-scaffold-verify` for `orphans: fail` and `orphans: warn` (CMN-ORPHAN-001).

### Changed

- ci-lint and ci-iac lock their Python tools with uv (`uv.lock`, `.python-version`), each with its own Dependabot entry that waits 8 days next to `exclude-newer = "7 days"` (SC-DEP-013, GS-DEPCOOLDOWN-001, CMN-DEPACTIONS-001).
- Image refresh: uv 0.14.0, hadolint 2.17.0, OpenTofu 1.13.14 (GHSA-9jm2-7fph-28cr), age 1.4.0 (`age-keygen` makes post-quantum keys by default, and one file cannot mix them with classic recipients), syft 1.58.0, grant 0.8.1, grype 0.124.0, semgrep 1.190.0, zizmor 1.33.1, ruff 0.17.8, wcmatch 13.0.2; Python 3.13.18; new base digests (CMN-SUPPLOCAL-001).
- A Dependabot run leaves out only the step whose secret it lacks, and the job summary names the secret (CI-024, CMN-BOTCHECKS-001).
- Docker Hub overviews are updated unless `DOCKERHUB_PUBLISH` is `false`, and only when the Docker Hub secrets exist (REL-PUB-002, CMN-NJORD-001-T3).
- `devops-ci` cancels a run in progress only for a pull request; `devops-security` and `hub-description` never cancel (CI-002, CI-058).
- The `scripts_ref` guards ask the job context for the repository of the running workflow, so they name no owner (CI-034).
- `issues_sync`, `issues-sync.py` and `contract_lock.py` are re-vendored from github-scaffold 1.25.4, and this repository's CI compares its vendored copies, sub-folders and submodule pins included (CI-080, CMN-ISSUESVENDOR-001).
- guardrails 1.25.3 and github-scaffold 1.25.4 (CMN-PIN-020). The CI-034 deviation is gone: the guards read `job.workflow_sha` (GR-JOBSHA-001, CMN-JOBSHA-001).
- Dependabot updates the markdownlint lock of the doc lint (SC-DEP-001), and the three Docker `python` ignores carry a review date (SC-DEP-003).
- `common-codeql` runs on a Dependabot pull request; it needs no secret (CI-024, CMN-BOTCHECKS-001).
- `common-client-contract` runs on a Dependabot pull request and leaves out only what needs `contract_token` or `container_token`; the job summary says what (CI-024, CMN-BOTCHECKS-001).
- The job summary of `common-scaffold-verify` and `common-ansible-verify` says what a Dependabot run leaves out without `packs_token` (CI-024, CMN-BOTCHECKS-001).

### Fixed

- The suppression checker reads diff hunks by state, so a removed line that starts with `++` is content, not a header; it takes one prefix off each header and reads uncommitted files in a local run (CMN-AUDIT22-001-T1, CMN-SUPPLOCAL-001).
- Reminders and tracking issues: UTC dates, quoted review dates, only the issues of the job token or the caller, and the ignore files of this repository only (CMN-AUDIT22-001-T2).
- `read-thresholds.sh` returns no comment and no quote and fails on an empty value; threshold drift compares an extra key that the pack defines (CMN-AUDIT22-001-T3).
- The release list is read to its end, and each job of a nested pin is checked (CMN-AUDIT22-001-T4).
- The licence deny gate matches whole ids, so `GPL` no longer hits `LGPL-*`, and evaluates `OR` (CMN-AUDIT22-001-T5).
- The caller harness keeps its base commit and reads a quoted `on` key (CMN-AUDIT22-001-T6).
- `check-sops-ciphertext.sh` refuses a plaintext value, and `common-required-jobs` fails an aggregate whose jobs all skipped unless `allow_all_skipped` is set (CMN-AUDIT22-001-T7).
- The scripts checkout takes `checkout_token`; `common-ansible-verify` ignores `scripts_ref` with a warning until the next major removes it (CMN-AUDIT22-001-T8).
- The concurrency check requires a group in a caller workflow (CMN-AUDIT22-001-T9).
- The image signature check binds the certificate to the signing repository (`--certificate-github-workflow-repository`, SC-SIGN-002, CMN-AUDIT22-001-T10).
- Downloads are bounded in time and stay on https, and a percent-encoded secret in a log is found (CMN-AUDIT22-001-T11).
- The vendored-copy check compares copies in sub-folders, and the mock API server is stopped before its folder is removed (CMN-AUDIT22-001-T12).
- `common-secret-leak` reads only the logs of the containers the test started (CMN-LEAKSCOPE-001).
- The link linter resolves relative links like the canonical linter of github-scaffold (CMN-LINKCONV-001).
- `ops-repo-ci` runs the nested pin and concurrency checks with PyYAML, and pins `checkout-guardrails` at a released commit.
- The local runner gives a called workflow each secret that the top caller passes, as CI does, with the host's token as a stand-in (CI-008).
- Tests show that `common-secret-leak` does not read a container that existed before the test command, also when it is gone at the time of the read (CMN-LEAKSCOPE-001).
- commondevops's pip and npm Dependabot entries attach the git registry, and the pip entry allows external code, so the updater can clone the submodules (SC-DEP-005).
- `common-dependency-review`: a denied `*-only` licence no longer fails a package under the `*-or-later` form, and `X-only AND MIT` no longer passes a denied `X-only`. The action gets no deny list; `scripts/dependency_licenses.py` compares the same changes, and each form is denied by its own name, so an entry `X-or-later` no longer reaches another version (CMN-DEPLICENSE-001, SC-LIC-001).
- `common-dependency-review`: a `deny_licenses` entry that is no SPDX license id fails the step and is named, so a typo cannot deny nothing (CMN-DEPLICENSE-001, CI-035).
- `common-dependency-review` fetches its three scripts at the commit of the workflow through the contents API, not with a second checkout that CodeQL reads as the pull request head (`actions/untrusted-checkout/medium`).

## [6.35.0] - 2027-01-01

Workflow release: no image is republished.

### Changed

- `common-secrets-sast` and `common-infra-lint` run on a Dependabot pull request (CI-024, CMN-DEPBOTSKIP-001). The registry login and the scripts checkout use the job token, and the job summary says so. `ops-repo-ci` and `devops-security-orchestrator` no longer skip `secrets-sast` for Dependabot.
- The job still skips a Dependabot run when its `container_image` is a private `ghcr.io/pirlruc/` package, the default included, because only `container_token` can pull it; a caller that passes a public image gets the scans and needs no `if:` of its own. `actions_expr` evaluates `startsWith` for the tests.

## [6.34.0] - 2026-12-30

Workflow release: no image is republished.

### Added

- `common-scan-upload`: sends the scan reports of a push, schedule, or manual run on the default branch to a findings server such as DefectDojo, with the identity token of the job and no stored key. An address that does not answer warns; a refused report fails. A manual run can send the reports of an earlier run with `run_id` (CI-071, REL-PUB-007, CMN-SCANUPLOAD-001).

### Changed

- `docs/issues.yml` owns the 19 open Epics that other waves had filed without it, so a plain sync leaves no orphan.

## [6.33.0] - 2026-12-23

Workflow release: no image is republished.

### Added

- `common-eol-watch`: one issue for each version in use that is close to its end of life or past it, with the dates of endoflife.date (CMN-EOLWATCH-001).
- `common-restore-check`: compares the stores of a backup and its restore, restores a seeded stack into an empty one, and compares the rows. It fails when a test password is in a process argument (INFRA-DR-005, INFRA-DR-008, INFRA-DR-009, CMN-DRPARITY-001).
- `common-supply-chain`: `sbom_path` and `sbom_artifact` scan a CycloneDX file of the caller's build instead of the directory, with the same gates (SC-VULN-001, SC-LIC-001, CMN-SBOMIN-001).
- `common-tenant-outsider`: version 2 of the seed file, with several identities, identifiers per identity, and roles. The old format still works (APP-TENANT-002, CMN-TENANTIDS-001).
- Caller harness: `needs` in a case orders two calls.
- `ops-repo-ci`: `check_vendored_copies` compares each script with a `Vendored from` header with its source at the commit that the workflows pin (CI-034, CMN-VENDORPIN-001).
- `scripts/check_local_coverage.py` fails when a local run neither ran nor named a job of the workflow (CI-008, CMN-SKIPLIST-001).
- `common-client-contract` and `common-hermetic-tests`: the optional secret `container_token`, with `container_registry` and `container_username`, logs in to a registry for a private image. No new job permission (CMN-LEAKLOGIN-001).

### Changed

- **Every job that checks out `scripts_ref` refuses a branch name before the checkout.** A full commit SHA and a release tag pass (CI-034, CMN-REFGUARD-001).
- `check_workflow_jobs` fails when a job checks out another repository at an input ref with no test of that ref before it (CI-034, CMN-REFGUARD-001).
- `check_workflow_policy` fails on an artifact without `retention-days`, or kept longer than the CI profile allows. `common-secrets-sast` keeps its results for 1 day instead of 7 (CI-041, CMN-RETAINPOL-001).
- `run-ops-local.sh` runs calls with `needs`, with the results and outputs of the jobs before them, and lists the jobs whose condition is false (CI-008, CMN-LOCALNEEDS-001).
- `common-client-contract` runs `contract_lock.py` from this repository at its own commit, so `contract_token` needs no access to the scaffold (CMN-LEAKLOGIN-001).
- Dependabot reads the composite actions below `.github/actions` (SC-DEP-001, CMN-DEPACTIONS-001).
- Every containerdevops pin moves from 6.25.0 to 6.27.0 (CI-070).

## [6.32.0] - 2026-12-23

Workflow release: no image is republished.

### Added

- `common-secret-leak`: optional `container_login`, `container_registry`, `container_username` and the secret `container_token` log in to a registry before `test_command`, so a stack can pull a private image. The login uses `--password-stdin` and the job logs out at the end. Off by default (CMN-LEAKLOGIN-001).

### Changed

- `common-secret-leak` requests `packages: read`, because a token is limited to the permissions of the reusable job. A caller must grant `packages: read` on the calling job, or the run fails with `startup_failure` (CI-031). No workflow in the organization calls it yet, so this is a minor release.

## [6.31.0] - 2026-12-22

Workflow release: no image is republished.

### Added

- `ops-repo-ci`: `check_rescan_parity` fails when a `rescans` entry of the security orchestrator uses other dockle exemptions or another Trivy ignore file than the build of the same image in the caller, or when no entry was compared (CI-047, CI-035, CMN-RESCANPR-001). A rescan that is stricter than its build fails the schedule on rules instead of news: containerdevops' weekly rescan of `ci-container` failed this way on 2026-12-22. `devops-ci` turns it on.
- The caller harness accepts `modes` in a case: one pass and fail pair per named mode of a workflow, with calls named `<workflow>-<mode>-pass` and `-fail`. The old shape still parses (CMN-HARNESSMODE-001). `common-infra-lint` has a `dockerfile` mode, so hadolint has its own fail call.
- `devops-security.yml` lists the stale `ci-run-*` versions of ci-lint, ci-supply-chain and ci-iac every week with containerdevops `container-registry-sweep` 6.25.0. It deletes nothing (CMN-SWEEP-001).

### Fixed

- The weekly rescan of `ci-lint-alpine` did not accept `settings.py`, which its build accepts for both variants (CMN-RESCANPR-001).

### Changed

- Every containerdevops pin moves from 6.24.0 to 6.25.0. Its reusable workflows did not change between the two; 6.25.0 adds the registry sweep and reads every line of its list inputs.
- `docs/workflows.md`: `common-python-scripts-test` names the checks it leaves out and points to pydevops `python-scripts.yml` for the whole Python profile (CMN-SCRIPTSDOC-001).

## [6.30.0] - 2026-12-22

Workflow release: no image is republished.

### Added

- `common-fleet-liveness`: from a schedule in another repository, fails for a listed repository with commits but no workflow run, or with a merged pull request whose head has no check suite. An API error fails (CI-072, CI-035, CMN-FLEETLIVE-001). This repository runs it weekly for the six ops repositories once `FLEET_LIVENESS_TOKEN` is set.
- `common-image-guard`: fails a Dependabot pull request that changes a listed image path, so an image change does not merge without a build and a scan. `devops-ci` turns it on for `docker/` (CMN-IMGGUARD-001).
- `ops-repo-ci`: `hash_locked_files` resolves each listed lock with `uv pip install --dry-run --require-hashes` for `hash_lock_python`, and fails when a pin or a hash is missing (CI-039, CMN-LOCKCHK-001).

### Fixed

- `devops-security-orchestrator` read the visibility from `github.event.repository.private`. On a schedule a missing field compares equal to `false`, so a private caller could get a blocking Scorecard. A job now reads the visibility from the API, and an error counts as not public (CMN-VISIBILITY-001).
- `common-release-digests`, `common-infra-lint`, `common-config-lint` and `common-python-scripts-test` read only the first line of a list input (CMN-LISTALL-001).
- The caller harness kept the last level of a permission scope that two jobs declare, so a `write` scope could be reported as `read` (CMN-HARNESS-003).

## [6.29.0] - 2026-12-21

Workflow release: no image is republished.

### Stricter gates

- `check_ignore_horizon` reads every entry of a Trivy ignore file. It skipped an entry whose first key is not `id`, one with a quoted key, and one in flow style. A line that it cannot read fails. It also skipped each folder named `guardrails` or `scaffold`, not only the two submodules (DOCKER-SEC-001, CI-035, CMN-GATEINT-001).
- `check_concurrency_groups` fails when a group names an input such as `dockerfile` and leaves out the list that replaces it, `dockerfiles`. `concurrency_suffix` in the group is also accepted (CI-058, CMN-GATEINT-001).
- `check_concurrency_groups` fails when two reusable workflows of a repository have the same group text, because a caller of both has one cancelled. `ops-repo-ci` and `common-policy` run it (CI-058, CMN-CONCNAME-001).

### Added

- `common-suppression-diff`: `pinned_script: true` runs the checker of `scripts_ref`. A pull request can then not change its own gate, and the caller vendors nothing (CMN-GATEINT-001).

### Fixed

- `pin-dhi-digests.sh` did not change a `FROM` line, only `COPY --from=`, and left out `docker/ci-iac/Dockerfile` without arguments.
- The scheduled rebuilds of the three images are signed, a release is compared with the last tag that has an image, and a new run does not cancel one that publishes. containerdevops 6.24.0 (CMN-PUBSAFE-001).
- `artifact-sweep` passed when it could not list the artifacts or the caches (CI-035, CMN-GATEINT-001).
- A code scanning upload that fails in `common-supply-chain` or `common-scorecard` shows a warning (CMN-GATEINT-001).
- `common-suppression-diff` has a base branch on a schedule (CMN-GATEINT-001).
- Two calls of `common-suppression-diff` with different inputs cancelled each other (CI-058, CMN-GATEINT-001).

## [6.28.0] - 2026-12-21

Workflow release: no image is republished.

### Stricter gates

- `common-tenant-outsider`: a path item that is a `$ref` fails, because its routes were skipped. A POST, PUT, PATCH, or DELETE fails when no GET proves its identifiers to the member, because a made-up identifier also answers 404. Name a route without such a GET in the new input `unproven_routes` (CMN-TENANT-002).
- `ops-repo-ci` with `check_workflow_jobs`, and `common-policy`: a job `required` that calls `common-required-jobs` has to need every other job of its workflow, except one that only a schedule starts (CI-044, CMN-REQUIRED-001).
- `devops-security-orchestrator`: an entry with `release_image` scans `latest` when a scheduled build moved it after the newest release (CI-029, CMN-RESCANREF-002).
- shfmt 3.15.0 and lychee 0.24.2 on the runner. The new shfmt can report a script that 3.11.0 accepted (CMN-TOOLPIN-002).

### Added

- `common-python-scripts-test`: the input `omit`, for tests beside the scripts (CMN-PYTEST-002).
- `scripts/caller_harness.py`: `--source` and `--root` test the reusable workflows of another repository with its own case file (CMN-HARNESS-002).
- The self-CI has one job `required` over all others (CMN-REQUIRED-001).

### Fixed

- `common-release-verify` prints the first error line of a long tool output, and not only its end (CMN-RELCHECK-002).

### Deviations

- CI-034, until 2027-03-31: newer reusable workflows read their commit from the job context and not from an input (CMN-JOBSHA-001).

## [6.27.0] - 2026-12-21

Workflow release: no image is republished. No existing gate changes.

### Added

- `devops-security-orchestrator`: an entry of `rescans` or `posture_rescans` takes `release_image` and `tag_suffix` instead of `image`. The scan reads the digest from the newest release that published the image, so an image release needs no second commit for the rescan (CI-029, CMN-RESCANREF-001).

### Changed

- The weekly security run scans the newest published images by release and not by a literal digest. The images that jobs run in stay literal digests (CI-026).
- Every containerdevops caller pins 6.22.0. Its `container-compose-rescan` verifies the signature of the images that Compose files and Dockerfiles use (CMN-IMGVERIFY-001).

## [6.26.0] - 2026-12-21

Workflow release: no image is republished. No existing gate changes.

### Added

- `common-client-contract`: the contract lock is current, and the committed client is the generated one (CMN-CONTRACT-001, CMN-CLIENT-001).
- `common-tenant-outsider`: every documented route answers a user of another tenant with 403 or 404 (CMN-TENANT-001).
- `common-hermetic-tests`: tests run without a network, and again with a moved clock (CMN-HERMETIC-001).
- `common-secret-leak`: marked values of a test are not in the database dump, the container logs, or the mail (CMN-LEAK-001).
- `common-migration`: a database with rows upgrades from the last release, and the new migrations replay down and up (CMN-MIGRATE-001).
- `common-canary`: counts of a live service stay above a floor, on a schedule (CMN-CANARY-001).
- `common-python-scripts-test`: tests, coverage, and ruff for a few Python helper scripts (CMN-PYTEST-001).
- `common-config-lint`: YAML, JSON, TOML, JSON Schema, nginx, Caddy, and systemd files (CMN-CFG-001).
- `.github/actions/mock-api`: a server that drops connections and answers 429, for the retry path of an action or a client (CMN-ACTEST-001).

## [6.25.0] - 2026-12-21

Workflow release: no image is republished.

### Stricter gates

- `common-threshold-drift`, `ops-repo-ci` with `check_ignore_horizon`, and `common-policy` fail with the name of the secret when the guardrails token is empty. The job failed before too, at the checkout and without a reason.

### Added

- `common-policy`: dates of scanner ignores, workflow policy, and silent schedules in one job. A caller needs one `uses:` line and no script of its own (CMN-POLICY-001, CMN-LIVE-001).
- `.github/actions/checkout-guardrails`: check out the private guardrails submodule at the pinned commit (CMN-GRCHECKOUT-001).
- `common-deviation-reminder`: one issue for each deviation that is close to its review date (CMN-REVIEWDUE-001).
- `common-version-preflight`: the version sources agree on a pull request, and match the tag on a release. It stops before the first side effect when the release exists (CMN-PREFLIGHT-001, CMN-VERSION-001).
- `common-release-rehearsal`: the build side of a release on a pull request, with read permission and without a public signature (CMN-REHEARSE-001).
- `common-release-verify`: assets, checksums, signatures, provenance, and image digests of a published release, also of an older tag (CMN-RELCHECK-001).
- `devops-security-orchestrator`: an entry of `rescans` takes `dockle_ignore`, `dockle_accept_files`, and `vendor_vex`. The last one is for advisory entries: a blocking entry with it fails.

### Changed

- Every containerdevops caller pins 6.21.0. The `ci-lint` caller passes `dockle_accept_files: settings.py`, because containerdevops no longer exempts an image by default.
- The weekly security run keeps one issue open for each deviation that is close to its review date.
- The posture scans use the statements of the image vendor (`vendor_vex`), and list each finding that they hide.
- `common-release` and `common-release-sign` select the files and write the checksums with one script. The script comes from the commit of the called workflow.
- `scripts_ref` of `common-release-sign` is deprecated and ignored.
- The local runner runs composite actions and has the `job` context.

## [6.24.1] - 2026-12-21

Workflow release: no image is republished. Skip 6.24.0 when you pass a path as `concurrency_suffix`.

### Fixed

- `common-secrets-sast`, `common-supply-chain`, and `common-scorecard` replace each character of `concurrency_suffix` that an artifact name cannot hold with `-`. With a path as the suffix, such as `docker/Dockerfile`, the upload in 6.24.0 failed the job (CI-058).
- `check_workflow_jobs` rejects an artifact name with the raw suffix, and the local runner rejects a name that GitHub does not accept.

## [6.24.0] - 2026-12-21

Workflow release: no image is republished. Read **Stricter gates** first. A caller that passed without a check can now fail.

### Stricter gates

- `common-buf` and `common-swift` fail when `working_directory` does not exist, or when it has no `.proto` files or no `Package.swift`. Pass `allow_missing: true` for a repository that has none yet (CI-035).
- `common-openapi-diff` fails when `base_ref` does not resolve. It passed without a comparison. A push now compares with the commit before the push, and a run without a base says that nothing was compared.
- `license_engine: spdx-deny` reads the declared license too. syft writes `NOASSERTION` as the concluded license, so no package ever matched the deny list. A missing SBOM fails (SC-LIC-001).
- The installer replaces a tool on the runner that is not the pinned release. `common-infra-lint` used the shellcheck of the runner and not 0.12.0, so new findings are possible (CI-039).
- `common-supply-chain` also scans `scripts/markdownlint` of the caller.
- The workflow policy checks fail in a folder without workflows, and read `.yaml` files.

### Added

- `scripts/run-ops-local.sh` runs the ops jobs of a caller on this machine at the pinned SHA, and names each job that it cannot run (CMN-PARITY-002).
- `common-release-sign`: `static_files`, `generate_sbom`, and `attest`. With `attest: false` a private repository can sign (CMN-REL-002).
- `devops-security-orchestrator`: `container_image`, `mount_runner_git`, and `install_runner_packages` (CMN-SECORCH-003).
- `ops-repo-ci`: `nested_pin_repos` and `nested_pin_max_days` report a nested pin that stays behind the newest release (CMN-NESTED-001).
- `scripts/caller_harness.py` calls every reusable workflow from a second repository, with inputs that must pass and inputs that must fail (CMN-HARNESS-001).

### Changed

- `common-scaffold-verify` waits up to `sync_wait_minutes` (default 10) for the issue sync, so a correct merge does not fail the default branch (CMN-RECON-003).
- `concurrency_suffix` is also in the artifact and SARIF names, and `check_workflow_jobs` enforces it. Without a suffix the names do not change (CMN-ARTNAME-001).
- `ops-repo-ci` mounts the runner git by default, because the default image has no git.
- actionlint runs in batches. More than 40 workflow files no longer fail the job.
- codeql-action 4.39.7.

### Fixed

- A caller without a guardrails or scaffold submodule passes the gitlink step of `common-scaffold-verify` and `common-ansible-verify`.

## [6.23.0] - 2026-12-21

Workflow release: no image is republished. Four gates that passed without a check now fail, and the token audit covers two more tokens.

### Changed

- Every containerdevops caller pins 6.20.0. The next image release signs the digest that its tags resolve to (SC-SIGN-001).
- `devops-security-orchestrator` audits the expiry of `repo_token` and `scripts_token` too. A token without an expiry, or with more than 90 days left, now fails the audit (CI-038, CMN-GATE-003).

### Fixed

- `common-buf` works with a `working_directory` below the root. `buf breaking` looked for `.git` inside that directory and failed.
- `common-ios-xcode` fails when there is nothing to build, and when `run_maestro` is true and the flows directory is missing. `common-ansible-verify` fails when a named `check_script` does not exist. `common-security-aggregate` fails without job results (CI-035, CMN-GATE-003).
- `check-token-expiry.sh` gives curl the token on stdin. It was a command argument, which every local process can read.

### Added

- `docs/issues.yml` proposes CMN-IMGVERIFY-001 (verify the signature of every org image that a repository uses), CMN-ARTNAME-001 (unique artifact and SARIF names in parallel calls), and CMN-RESCANREF-001 (rescan the newest digest without a digest release). No workflow changes.

## [6.22.1] - 2026-12-21

Digest and fix release: no change under `docker/`, so no image is republished.

### Changed

- `scripts/install-common-tools.sh` installs shellcheck 0.12.0, the version in ci-lint 6.22.0. It adds SC2337, so a caller of `common-infra-lint` can see new findings.
- Reusable defaults, rescans, and package docs pin the 6.22.0 image digests (CI-062). The v6.22.0 release has a digest section for each of the three images, which closes CMN-CHECKOUT-001.

### Fixed

- Eight workflow steps no longer pipe a command into `grep -q` under `pipefail`, where the result depends on timing (shellcheck SC2337). An image release could skip its publish, `common-dco` could report a signed commit, and `common-buf` or `common-swift` could find no files.
- `scripts/check-ci-local.sh` uses a host actionlint, shellcheck, or hadolint only at the pinned version, and runs the image otherwise. hadolint uses the threshold of CI (CI-008).
- `common-scorecard` fails on a cancelled Scorecard step, which counted as a pass (CI-035). The error for a missing SARIF names the branch limit of Scorecard.

### Added

- `docs/issues.yml` proposes CMN-HARNESS-001 (call each reusable from a second repository), CMN-NESTED-001 (nested pins against the newest release), and CMN-REVIEWDUE-001 (a reminder before a review date). No workflow changes.

## [6.22.0] - 2026-12-21

Image release: `ci-lint`, `ci-supply-chain`, and `ci-iac` are republished, and no scan needs an ignore entry. Two changes can report new findings to a caller: the newer tools on the runner, and `common-supply-chain`, which now scans `scripts/requirements.txt`.

### Changed

- The three images build on Go 1.27.5 and the current DHI bases, which ship OpenSSL 3.5.10. The in-image OpenSSL upgrade is gone, and ci-iac scores 96.93% in dive, so its 94.5% floor and the DOCKER-PERF-001 deviation are gone too (CMN-DIVE-001, CMN-IACGO-001).
- `ci-iac`: OpenTofu 1.13.12 (a security release) and tflint 0.66.0. `ci-supply-chain`: trivy 0.77.0. `golang.org/x/net` is 0.64.0 in every Go tool that uses it.
- `ci-lint` and `scripts/requirements.txt` have semgrep 1.189.0 with mcp 1.30.0 and wcmatch 11.2. `scripts/ci-overrides.txt` overrides the two semgrep pins that held advisories. Findings and scanned files are identical, see `docs/scanner-exceptions.md`. The DOCKER-SEC-001 deviation, `.grype.yaml`, and `.trivyignore` are gone (CMN-MCP-001).
- `scripts/install-common-tools.sh` installs the versions of the images: hadolint 2.15.1, shellcheck 0.11.0, gitleaks 8.30.1, trivy 0.77.0, syft 1.57.2, grype 0.122.1, and grant 0.8.0. A caller that runs these tools on the runner can see new findings.
- Every containerdevops caller pins 6.18.0. The published rescans run dockle, and `devops-security-orchestrator` accepts `run_dockle` in each `rescans` entry (DOCKER-LINT-005).
- Reusable defaults, rescans, and package docs pin the `ci-lint` 6.21.0 digests (CI-062).

### Fixed

- `common-supply-chain` scans `scripts/requirements.txt` and `scripts/ci-requirements.in`. It skipped both paths in the repository of the caller too, so a vulnerable pin there was never reported (CMN-MCP-001-T3). A caller with such a file can see new findings.
- gitleaks in `ci-lint` has brotli 1.2.8 (GO-2026-6888) and reports its version (CMN-GITLEAKS-001).
- `tofu` in `ci-iac` reports `1.13.12`. It was a development build that printed `-dev`.

## [6.21.0] - 2026-12-21

Workflow and tooling release. The tag republished `ci-lint`, because its renewed ignore file is under `docker/`; the Dockerfile did not change. New inputs default to the old behaviour, with three exceptions that turn a false pass into a failure: a missing `spec` or `specs_dir`, a cancelled aggregate step, and a weaker or deleted gate in the suppression diff.

### Changed

- `docs/guardrails` is 1.23.0 and `.github/scaffold` is 1.23.0. The sync adds the Claude Code and Antigravity copies of the agent rules.
- `scripts/issues_sync` and `scripts/check-guardrails-packs.py` are re-vendored from scaffold 1.23.0. `issues-sync.py` accepts `--guardrails-root` (CMN-SELFPACK-001), and the hashed requirements include `jsonschema`, so `common-scaffold-verify` validates the deviation file against the schema of the pinned pack.
- CI and `scripts/check-ci-local.sh` run the tests through `scripts/run-script-tests.sh`. The local script also runs the suppression diff, the manifest check, and the agent-instruction check (CI-008).
- The DOCKER-SEC-001 scanner ignores and their deviation are renewed to 2027-01-03. A new scan of ci-lint 6.20.0 finds the same mcp 1.29.0 advisory and no other high Python finding. semgrep 1.190.0 still requires `mcp==1.29.0` (CMN-MCP-001). The date is the furthest `check_suppressions.py` accepts.
- `common-threshold-drift` compares every key of every vendored profile with the pinned pack, lists included, and fails when it compared nothing (CMN-DRIFT-002). `extra_keys` names the caller's own keys. A caller that passes `drift_script`, or has `scripts/check-threshold-drift.sh` and passes no `extra_keys`, keeps its script.
- `ops-repo-ci` runs the published-digest check from the `scripts_ref` checkout. A caller can delete its copy of `check-release-digests.py`.

### Added

- `docs/issues.yml` lists the open Epics CMN-REL-001, CMN-REL-002, CMN-OPENAPI-001, CMN-CANARY-001, CMN-MIGRATE-001, CMN-POLICY-001, CMN-LEAK-001, CMN-PREFLIGHT-001, CMN-RELCHECK-001, CMN-REHEARSE-001, and CMN-ACTEST-001 (#436, #438, #437, #456 to #463), which existed only on GitHub.
- Epics CMN-GITLEAKS-001 (GO-2026-6888 in the gitleaks binary of ci-lint) and CMN-IACGO-001 (Go stdlib and module advisories that fail a ci-iac rebuild).
- `docs/issues.yml` proposes CMN-LIVE-001 (a reusable schedule liveness job) and CMN-LINKLINT-001 (the link linter from the pinned SHA). No workflow changes.
- `docs/issues.yml` proposes six reusable checks: threshold comparison, hermetic tests, tenant outsider test, contract lock, version sources, and the private guardrails checkout. No workflow changes.
- `ops-repo-ci` input `check_workflow_jobs` fails on a job skipped through its `needs` (CI-071, CMN-SKIPNEEDS-001), an optional ref input without the `github.sha` fallback, and a job with a write scope that accepts a branch (CI-034, CMN-INREF-001). The audit of ref inputs found four privileged jobs: `common-release`, `common-release-sign`, and the containerdevops build and publish workflows. The first two accept only a tag.
- `devops-security-orchestrator` input `check_alerts` compares the open code-scanning alerts of a pull request with its base, and fails on an alert dismissed without a deviation (CMN-ALERT-001, CMN-SUPP-003-T2).
- `pinned_link_lint` on `common-doc-verify` and `ops-repo-ci` runs the link linter of the pinned revision. That linter skips the same installed trees as the methodologies copy (CMN-LINKLINT-001).
- `update_existing` on `common-release` and `common-release-sign`, and tag pushes on `common-release-digests`. One tag-push workflow can now sign files and add image digests with `github.token` (CMN-REL-001).
- `concurrency_suffix` on `common-required-jobs` and `common-security-aggregate`, for a caller that runs either twice.

### Fixed

- `common-openapi-diff`, `common-tla-verify`, `common-scope-audit`, and the SwiftLint, SwiftFormat, and Maestro steps of `common-ios-xcode` run their helper scripts from a checkout of this repository at `scripts_ref`. They ran them from the caller, so a caller without a copy failed (CMN-CALLER-001, CMN-OPENAPI-001).
- `common-openapi-diff` fails when `spec` does not exist, and `common-tla-verify` fails when `specs_dir` has no model. Both passed, so a wrong path stayed green. `allow_missing: true` restores the old result.
- Parallel calls of those four workflows with different inputs no longer cancel each other.
- The suppression diff reports a deleted threshold key, the numeric keys it did not know (such as `min_image_efficiency_percent`), and a weaker flag, severity, or deny list. A deviation whose `repo_value` changes needs a new review date (CMN-GATE-002).
- The suppression diff counts Sonar and zizmor inline ignores, `.semgrepignore`, and `.gitleaksignore` (CMN-SUPP-003-T1). The last two have no trailing comments, so the citation is on the comment above the entry.
- The ignore-horizon check looks for the deviation in the entry itself, and reads a plain `.trivyignore`, where each line needs an `exp:` date and a deviation (CMN-GATE-002).
- The published-digest check covers pins without a tag, compares each image with the newest release that lists it, and reads `scripts/*.sh` (CI-062, CMN-GATE-002).
- `gate-aggregate.sh` fails on a cancelled step. It counted as a pass (CI-035).
- `common-ios-xcode` downloads the macOS SwiftLint archive. It pinned the Windows ARM build, so `run_swiftlint: true` always failed.
- `common-release-sign` verifies each signature and the provenance before it publishes (SC-SIGN-004).
- Parallel calls of `common-buf`, `common-swift`, `common-threshold-drift`, `common-release`, `common-release-sign`, and `common-release-digests` with different targets no longer share a concurrency group. `check_concurrency_groups.py` checks this, and that a dispatch branch does not match a called run (CMN-CONC-003).
- `scripts/check-python-profile.sh` also reads files that git does not track yet. A new script failed only in CI.

## [6.20.1] - 2026-12-18

Workflow and documentation release: no change under `docker/`, so `release-scope` does not republish images.

### Changed

- Write back published `ci-lint` `6.20.0` `linux/amd64` digests (`2d96d343…` Debian, `65bb571a…` Alpine) to reusable defaults, `devops-security.yml`, `scripts/check-ci-docker.sh`, and package docs (CMN-WF-006).

## [6.20.0] - 2026-12-18

### Added

- `common-sops-verify.yml` adds `require_files` (default `false`) and `concurrency_suffix` inputs, and `scripts/check-sops-ciphertext.sh` now validates YAML (`^sops:`), JSON (`"sops":`), INI (`[sops]`), and dotenv (`sops_...`) SOPS metadata headers (CMN-WF-006-T2).
- `common-ansible-verify.yml` makes `scenarios` optional (skipping Molecule when empty) and `requirements_yml` skippable when empty, and adds `working_directory`, `concurrency_suffix`, `checkout_guardrails`, and secret `packs_token` (CMN-WF-006-T2).
- `common-infra-lint.yml` adds `run_yamllint` (default `false`) and `yamllint_paths` (default `.`) inputs (CMN-WF-006-T2).
- `common-tofu-verify.yml` adds `concurrency_suffix` and `test_directories` (newline-separated) inputs (CMN-WF-006-T2).

### Changed

- `docker/ci-lint/Dockerfile` and `docker/ci-lint/Dockerfile.alpine` rebuild `actionlint` and `gitleaks` on `dhi.io/golang:1.27-*` (Go 1.27.5) and `github.com/klauspost/compress@v1.20.5` to clear Go stdlib and `compress` CVEs (CMN-WF-006-T1).

## [6.19.0] - 2026-12-06

Workflow and tooling release: no change under `docker/`, so `release-scope` does not republish images.

### Added

- Python quality profile gate (`scripts/check-python-profile.sh`, hash-locked `scripts/requirements-quality.txt` pinning `radon` and `interrogate`) in `devops-ci.yml` (`script-tests`) and `scripts/check-ci-local.sh` enforcing `PY-CPLX-001`, `PY-CPLX-002`, `PY-DOC-001`, and `PY-TEST-002` against `docs/guardrails/python/profile.thresholds.yml` (CMN-PY-001).
- `devops-security-orchestrator.yml` adds a `blocking` boolean input (default `true`) applied to `secrets-sast`, `supply-chain`, `scorecard` (public repositories only), and library `rescan` entries, leaving `posture` and `token-audit` unaffected (CMN-SECORCH-002).
- `docs/workflows.md` documents `devops-security-orchestrator.yml` inputs, secrets, caller permission matrix entry, and a minimal image-less caller example.

### Changed

- `devops-security-orchestrator.yml` makes `rescans` and `posture_rescans` optional with default `"[]"`, skipping `rescan` and `posture` when their list is `"[]"` while failing closed on `""`, passes literal containerdevops `scripts_ref` matching `uses:` (CI-034), and forwards `checkout_token` to `secrets-sast` and `supply-chain` for read-only script checkouts (`persist-credentials: false`) without widening caller permissions (CMN-SECORCH-002).
- Image, Hub, and security workflows and docs pin containerdevops 6.16.0 (`b556d6490dd6470d3488b973c91545d43427a2ce`) (CI-034), whose `container-image-pipeline` derives artifact and SARIF names from `image_name`.
- `devops-security.yml` drops the deprecated `container_scripts_ref` input and renames scheduled rescan SARIF categories (`trivy-image-<image>[-alpine]` and `trivy-posture-<image>[-alpine]`) to match `container-image-pipeline` 6.16.0 uploads.
- `scripts/check_suppressions.py` is split into `scripts/suppression_*.py` helper modules (`suppression_diff.py`, `suppression_gates.py`, `suppression_markers.py`, `suppression_parse.py`, `suppression_patterns.py`, `suppression_rules.py`). Callers of `common-suppression-diff.yml` vendor `scripts/check_suppressions.py` plus every `scripts/suppression_*.py` module it imports; a preflight fails fast if any imported module is missing while keeping single-file callers working.
- `scripts/lint-doc-links.py` is split into `scripts/doc_links_*.py` helper modules (`doc_links_fences.py`, `doc_links_parse.py`, `doc_links_root.py`), with unit tests and coverage added to `devops-ci.yml` and `scripts/check-ci-local.sh`.

### Deprecated

- `devops-security-orchestrator.yml` input `container_scripts_ref` is deprecated and ignored; rescan jobs pin containerdevops directly on `uses:` and `scripts_ref:` (CI-034). Removed in the next major release (CMN-SECORCH-002).

### Migration

- Callers of `devops-security-orchestrator.yml` that pass `container_scripts_ref` may drop it; image-less callers may omit `rescans` and `posture_rescans`.
- Repositories adopting containerdevops 6.16.0 that schedule published-image rescans must align `sarif_category` to `trivy-image-<image_name>[-alpine]` (library) and `trivy-posture-<image_name>[-alpine]` (posture), where Debian is unsuffixed and Alpine carries `-alpine` regardless of which variant owns the unsuffixed tag. After the renamed categories upload on the default branch, delete the old configurations in **Security → Code scanning → Tool status → Delete configuration** (not via the analyses DELETE API).

## [6.18.2] - 2026-12-06

Workflow-only release: no change under `docker/`, so `release-scope` does not republish images.

### Changed

- Image, Hub, and security workflows pin containerdevops 6.15.1 (`b7b9c0d582925e38fdb5a8258f9c2e2c8ea7c3da`) (CI-034), so the next image release writes every image's `## Image digests: <repo>` section and runs `release-digests` when the Alpine publish is skipped (REL-PUB-005).
- Image pipeline callers (`ci-lint-image.yml`, `ci-supply-chain-image.yml`, `ci-iac-image.yml`) drop the deprecated `commondevops_ref` input (ignored since containerdevops 6.15.0 because `common-release-digests` runs inline from its `uses:` pin).
- Handoff notes correct the silent-schedule investigation (the cause is not account-level, as sibling repositories on the same account still fire) and record the sibling adoption Epics.

### Fixed

- `scripts/check-ci-docker.sh` and the local-CI example in `docs/workflows.md` default to ci-lint 6.18.0 linux/amd64 (`sha256:32b4fca1…`) instead of 6.10.1 (CI-062).
- The copy-ready `container-published-rescan` job in `docs/workflows.md` grants `actions: read`, which the callee declares; without it GitHub rejects the call at startup.

## [6.18.1] - 2026-12-06

### Changed

- Reusable `ci-lint` and `ci-supply-chain` defaults, `devops-security.yml` rescans, and package docs pin the published 6.18.0 linux/amd64 digests (CI-062).
- Published rescans verify the cosign 3 signatures (CMN-RESIGN-001).

### Fixed

- The package and Docker Hub "Verify a publish" examples match the signer identity `pirlruc/containerdevops/.github/workflows/container-publish.yml` and verify against `ghcr.io`, where the signatures are stored. The ci-supply-chain examples no longer point at the unsigned 5.6.1 digest.

## [6.18.0] - 2026-12-06

### Added

- `ops-repo-ci` adds opt-in `check_workflow_policy` (`workflow-policy` job) running `check_concurrency_groups.py` (CI-058) and `check_workflow_permissions.py` (CI-025) against caller workflows (CMN-PERM-002).
- `ops-repo-ci` adds opt-in `check_schedule_liveness` (`schedule-liveness` job), which reports a scheduled workflow whose last `schedule` run is older than its cron allows (CMN-CRON-001).
- Self-CI enables `check_workflow_policy` and adds a `script-tests` job running the hash-locked pytest suite (`scripts/requirements-test.txt`) with 95% branch coverage.

### Changed

- Scaffold verify reads the vendored issue-sync script and the committed gitlink pins. It does not clone github-scaffold.
- ci-lint and ci-iac package docs pin the published 6.16.0 linux/amd64 digests (CI-062).
- `ops-repo-ci` runs `check_ignore_horizon.py` from the commondevops pin against the caller tree, and reads the pinned pack with the existing guardrails token (DOCKER-SEC-001).
- `common-release-digests` runs inline with no checkout (removing `scripts/append-release-digests.sh`), fails closed outside `release: published` or `ghcr.io/<owner>/`, writes per-repository `## Image digests: <repo>` sections while stripping only owned and legacy bare `## Image digests` sections, and re-reads/retries after `gh release edit` to recover from concurrent writers (CMN-CHECKOUT-001, REL-PUB-005).
- Image, Hub, and security workflows pin containerdevops 6.14.0 (`58b3c3ce7ba9c21222ee482530bc4329eb222084`) (CI-034).
- `ci-iac-image.yml` passes `min_image_efficiency_percent: "94.5"` backed by `DOCKER-PERF-001` (`CMN-DIVE-001`) until the DHI base ships OpenSSL 3.5.10.

### Deprecated

- `common-release-digests` input `scripts_ref` is deprecated and ignored; passing a non-empty value emits a warning and the input will be removed in the next major release (CMN-CHECKOUT-001).

### Fixed

- `devops-security.yml` declares top-level `permissions: {}` and moves its five scopes onto the `security` job so OpenSSF Scorecard `Token-Permissions` scores 10 (CMN-PERM-002, CI-025).
- ci-lint, ci-supply-chain, and ci-iac upgrade OpenSSL to 3.5.10 in the final stage (Debian `3.5.10-1~deb13u1`, Alpine `3.5.10-r2`) because the DHI bases still ship 3.5.9 (DOCKER-BUILD-006). This tag republishes all three images, signed with cosign 3 (CMN-RESIGN-001).

## [6.17.1] - 2026-12-05

### Changed

- The security orchestrator accepts a commondevops scripts pin and a per-image `verify_signature` flag. The rescan workflow pin is containerdevops `5ede321`. These images stay unverified until a publish signs them with cosign 3.

## [6.17.0] - 2026-12-05

### Added

- `devops-security-orchestrator` runs the scheduled security jobs. The caller passes the image list. Posture scans stay advisory (CMN-SECORCH-001).
- `ci-lint`, `ci-supply-chain`, and `ci-iac` call `container-image-pipeline`. Debian owns the unsuffixed ci-lint tag. ci-iac stays Debian-only. A workflow-only release does not republish (CMN-PIPE-ADOPT-001).

## [6.16.1] - 2026-12-05

### Changed

- Reusable defaults and the scheduled rescan read the published 6.16.0 digests (CI-062).

## [6.16.0] - 2026-12-05

### Added

- `common-security-aggregate.yml` fails when a needed job's result is not success or skipped (CMN-SECAGG-001, CI-044).
- `scripts/check_concurrency_groups.py` requires the caller workflow and the ref on a reusable group (CMN-CONC-001, CI-058).
- `scripts/check_ignore_horizon.py` fails a scanner ignore outside `vuln_ignore_max_days` (CMN-IGNORE-002, DOCKER-SEC-001).

### Changed

- ci-supply-chain builds syft 1.57.2, grype 0.122.1, and grant 0.8.0 from their tags and replaces `github.com/blakesmith/ar` with `github.com/sbomify/ar` `cac91ea00b05` (CMN-IMG-004, SC-TRIAGE-002). Go overrides use `-modfile`, so the binary records the tag.
- Image workflows pin containerdevops 6.11.0. A release republishes an image only when that image's directory changed.
- `common-supply-chain` defaults to the 6.10.1 Debian digest (CI-062). Its workflow permissions are empty.
- Self-CI calls `ops-repo-ci` (CMN-SELFCI-001). The pins job stays at the top level so the ruleset check stays `pins / pins`.
- Tool downloads in `install-common-tools.sh` go through `fetch-verified.sh` (CI-054).
- The semgrep ignore and its deviation review are 2026-12-19, inside the citation window. An unscoped entry cites DOCKER-SEC-001.

### Fixed

- A reusable concurrency group names the caller workflow, so a pull request no longer cancels the default-branch run (CI-058).

## [6.15.0] - 2026-12-05

### Added

- `common-ios-xcode.yml` builds on macos-15. SwiftLint, SwiftFormat, and Maestro are checksum-pinned. `common-swift.yml` stays the Linux package gate (CMN-IOS-001).
- `common-tla-verify.yml` runs TLC on a committed model with tla2tools 1.7.4 and a digest-pinned JRE (CMN-SPEC-001, CI-068).
- `common-openapi-diff.yml` fails a breaking OpenAPI change with checksum-pinned oasdiff 1.42.0 (CMN-SPEC-001).
- `common-scope-audit.yml` lists changed paths the linked task does not name. It does not fail the job (CMN-SCOPE-001).
- The suppression diff also flags scanner ignore files and tool-specific inline ignores (CMN-GATE-001, CI-067).
- Self-CI runs CodeQL for GitHub Actions.

### Changed

- `docs/guardrails` is 1.19.1 and `.github/scaffold` is 1.18.0. Sync records the infra archetype.
- Reusable concurrency groups no longer include `github.run_id` (CI-058).
- `common-scaffold-verify` checks out the scaffold and guardrails pins before the manifest and `SCAFFOLD_REF` steps, passes `GH_TOKEN` to the orphan report, and accepts a changelog version newer than the newest tag (CMN-VERIFY-001).
- Scheduled minutes moved by one so the committing user is the schedule actor.

## [6.14.0] - 2026-12-04

### Added

- `common-required-jobs.yml` fails unless every job in the caller's `needs` map succeeded or was skipped (CMN-AGG-001).

### Fixed

- `scripts/check_suppressions.py` exempts its own path, not every file with that name, and attributes lines removed from a deleted file to that file (CMN-SUPP-002).

## [6.13.0] - 2026-12-03

### Added

- `common-suppression-diff.yml` fails a diff that adds a suppression marker or lowers a numeric gate (CMN-SUPP-001). Callers vendor `scripts/check_suppressions.py`.

## [6.12.0] - 2026-11-24

### Added

- `common-codeql.yml` runs CodeQL for the languages the caller names. `runs_on` defaults to `ubuntu-24.04`. A private repository without code scanning sets `run_codeql` false.

## [6.11.0] - 2026-11-24

### Added

- `common-dco.yml` requires a Signed-off-by trailer on pull-request commits. Merge commits and bot authors are exempt. A run that is not a pull request skips the check.
- `common-dependabot-metadata.yml` writes a Dependabot update summary. Maintainer pull requests skip the job.

## [6.10.2] - 2026-11-24

### Fixed

- The infra-lint, secrets, and ops-repo-ci job-container defaults are the 6.10.1 Debian digest. That image has gzip, so `actions/checkout` can unpack.
- The published-image rescans use the 6.10.1 digests. The tag also republished ci-supply-chain and ci-iac because any `docker/` change runs every image workflow.

## [6.10.1] - 2026-11-24

### Fixed

- ci-lint installs gzip. actions/checkout runs tar, and tar cannot unpack a repository when the job container has no gzip.

## [6.10.0] - 2026-11-24

### Added

- `ops-repo-ci` runs infra lint, pin verify, doc verify, secrets, and Scorecard for a language workflow repository (CMN-OPS-CI-001).
- `scripts/check-release-digests.py` fails when a workflow pins an older tag than the newest release that published images.

### Fixed

- Blocking rescans use `trivy-ci-lint-debian`, `trivy-ci-lint-alpine`, `trivy-ci-supply-chain-debian`, and `trivy-ci-supply-chain-alpine`, the same categories the image workflows upload (CMN-POSTURE-001).
- Reusable `container_image` defaults are the published 6.8.0 Debian digests. The 5.6.1 defaults had no bash on the Alpine supply-chain tag and still carried fixable library CVEs (CI-026).
- `common-release-digests` concurrency is the workflow and the ref (CI-002).

### Changed

- Hub and Packages docs show 6.8.0.
- `docs/guardrails` is 1.17.1 and `.github/scaffold` is 1.14.2.

## [6.9.1] - 2026-11-24

### Changed

- Image workflows and the scheduled rescan pin containerdevops 6.8.0.
- `scripts/fetch-verified.sh` is the shared download helper. `install-common-tools.sh` sources it (CI-054).

## [6.9.0] - 2026-11-24

### Fixed

- Scorecard uses `github.token` when the caller secret is empty. An empty `repo_token` was replacing the action default, and the scan logged that no token was set. A missing SARIF file fails the job.
- The scheduled rescan reads the published 6.8.0 digests. The 5.6.1 digests still had fixable library CVEs, so the supply-chain and iac rescans failed.
- Weekly posture jobs upload the image-workflow category names on the default branch.

### Changed

- The README Dependabot example compares `github.event.pull_request.user.login` (CI-024).

## [6.8.0] - 2026-11-23

### Fixed

- Hub description and release-digest workflows declare concurrency (CI-002).
- ci-supply-chain rebuilds containerd at 2.4.2, including the tracing package that 2.4.2 imports. grant allows klauspost/compress 1.20.0, which that module requires.
- ci-lint records CVE-2026-115563 until semgrep stops requiring mcp 1.29.0.

### Changed

- Image and Hub workflows pin containerdevops 6.7.0 (`f0f9077ced9f79097e7597de1a2e00f8eb42e216`). The Hub reusable no longer overwrites `pirlruc/ci-container` from a caller's push.
- `docs/guardrails` is 1.17.0 and `.github/scaffold` is 1.14.0.
- Python locks are recompiled for ruff 0.17.5, zizmor 1.32.0, semgrep 1.185.0, and ansible-lint 26.11.0. mcp 1.29.0, opentelemetry-api 1.37.0, and wcmatch 8.5.2 stay, because semgrep pins them.
- Doc-hygiene tests install pytest from `scripts/requirements-test.txt` with `--require-hashes` (CI-039).
- `check-ci-docker.sh` defaults to the current ci-lint digest.

## [6.7.0] - 2026-11-23

### Added

- `common-doc-verify` accepts `run_hygiene`. The check fails on a machine-local path and on a link to a policed GitHub repository outside the caller's allowlist (CMN-HYG-001).

### Fixed

- Caller docs: `common-infra-lint` and `common-secrets-sast` need `packages: read`. The secrets job uploads JSON, not SARIF. A missing YAML or link script fails closed. Scorecard is pinned at v2.5.0. Check workflows that do not upload SARIF request no write scope (CMN-PERM-001). The documentation callers accept `runs_on` (CMN-RUN-001).
- A submodule URL ending in `.git` is the same repository as the name without that suffix.

## [6.6.0] - 2026-11-22

### Added

- `common-doc-verify` accepts `scripts_dir` and `python_requirements`. A caller can point YAML and link lint at `common/scripts/` and install ruff from its own hash-locked requirements (GR-LINTCFG-001, CI-039).

### Fixed

- `common-release-digests` checks out `pirlruc/commondevops` at `scripts_ref`. A reusable call otherwise checks out the caller, which does not contain `scripts/append-release-digests.sh`. A cross-repo caller that omits `scripts_ref` fails. Image refs whose tag starts with `v` plus a digit are looked up without that prefix.
- `.grype.yaml` ignores GHSA-qx49-fqc8-xw99. That is CVE-2026-115563, already ignored by Trivy, because semgrep 1.186.0 still requires mcp 1.29.0.

## [6.5.1] - 2026-11-20

### Fixed

- Tool downloads retry a transport failure and stop on a checksum mismatch. A truncated hadolint download was reported as a checksum error and was not retried.
- `.trivyignore` records CVE-2026-115563. semgrep 1.186.0 still requires mcp 1.29.0.

## [6.5.0] - 2026-11-14

### Added

- The reusable workflows a homelab caller uses accept `runs_on`, a JSON value for `runs-on`. The default stays `ubuntu-24.04`.
- `common-release-sign.yml` publishes with keyless signing and provenance. `common-release.yml` no longer requests `id-token` or `attestations`.
- `common-tofu-verify` and `common-sops-verify` accept `container_username` and `container_token` for a GHCR login from another organization.
- `common-sops-verify` `host_mode` runs the ciphertext check on the runner and does not pull an image.
- `common-tofu-verify` `test_directory` runs `tofu test` in that directory.
- `common-secrets-sast` uploads redacted gitleaks and semgrep JSON. `results_retention_days` defaults to 7.
- `common-ansible-verify` accepts `playbooks` for `ansible-playbook --syntax-check` and `public_submodules` for `git submodule update --init`.

### Fixed

- `check-sops-ciphertext.sh` requires `ENC[AES256_GCM` ciphertext, rejects a private key block, and skips `vendor/`, `docs/guardrails/`, and `.github/scaffold/`.

## [6.4.1] - 2026-11-13

### Fixed

- `semgrep_config` accepts space-separated registry packs. Each pack is one `--config`.

## [6.4.0] - 2026-11-13

### Added

- `common-swift.yml` runs `swift test` in digest-pinned `swift:6.1`. `macos` defaults to false.

### Fixed

- `common-buf` compares a push against the previous commit SHA (`.git#ref=`). `branch=HEAD~1` is not a branch, so every push failed.
- `install_runner_packages` no longer clears the container username and password. An empty credential still attempts a GHCR login.

### Changed

- semgrep 1.185.0 still requires `mcp==1.29.0` and `opentelemetry-api~=1.37.0`. The ci-lint image is not rebuilt. See `docs/scanner-exceptions.md`. actionlint v1.7.12, gitleaks v8.30.1, and trivy v0.76.2 are already current.

## [6.3.0] - 2026-11-13

### Added

- `common-buf.yml` runs `buf lint` and `buf breaking` (PROTO-LINT-001, PROTO-API-001).

## [6.2.0] - 2026-11-12

### Added

- `common-dependency-review.yml` runs pull-request dependency review (CI-046).
- `license_gate.py` skips package names listed in `LICENSE_GATE_EXCLUDE`.

## [6.1.1] - 2026-11-08

### Added

- `common-infra-lint`, `common-secrets-sast`, and `common-supply-chain` take `container_username` and `container_token`. A caller whose repository cannot be added to a personal-account package passes a `read:packages` token and the package owner's login. An empty token still uses `github.token`.

## [6.1.0] - 2026-11-07

### Added

- `common-supply-chain` takes `upload_sarif` (default true). A private repository without code scanning sets it false. The caller still grants `security-events: write`.

### Changed

- Image workflows pin containerdevops 6.5.0 (`b8c0746603eefdc89571b17c62d1e965b28ff31f`) and pass `environment: release` only on a release event.
- CI-032 and REL-PUB-004 are retired.
- `common-supply-chain` no longer sets `security-events: write` at workflow level.
- ci-lint, ci-supply-chain, and ci-iac rebuild on the current Go 1.27 and Python 3.13 DHI digests. shellcheck moves to the current `0-debian13` digest. Tool builds take `golang.org/x/net` v0.62.0, `golang.org/x/crypto` v0.58.0, and `golang.org/x/text` v0.43.0. Trivy moves to v0.76.2.
- mcp stays 1.29.0 and opentelemetry-api stays 1.37.0. semgrep 1.184.0 still requires those exact pins.

## [6.0.1] - 2026-11-07

### Fixed

- The missing-pack check runs the copy of the checker checked out with `scripts_ref`, so a caller does not need the script in its own tree.

## [6.0.0] - 2026-11-07

### Changed

- `common-doc-verify` runs shfmt and markdownlint unless the caller turns them off. That default change is breaking.
- Done-versus-open reconciliation runs on a default-branch push.
- Docs no longer tell a caller to pass `DEPENDABOT_GITHUB_TOKEN` as `checkout_token`.
- Image workflows skip a release that does not change `docker/`.
- A release that publishes an image appends the index and platform digests to the Release body.
- `common-release` fails when `attach_sbom` is set and the SBOM artifact is missing.
- `common-scaffold-verify` runs the missing-pack check. The checker is vendored, and the job checks out the private guardrails pin with `GUARDRAILS_READ_TOKEN`.
- `docs/guardrails` is 1.15.0. `.github/scaffold` is 1.12.0.
- Dependabot has a `gitsubmodule` entry outside the group.
- CI image bases use the current DHI digests. markdownlint overrides re2js 2.8.7 and katex 0.18.2.
- semgrep stays on 1.181.0 with mcp 1.29.0. semgrep 1.182.1 pulls mcp 2.x, which this image does not take.

## [5.8.0] - 2026-11-01

### Added

- `common-release` `sign: true` signs each attached file with keyless
  `cosign sign-blob` (a `<file>.sigstore.json` bundle) and records SLSA
  provenance with `actions/attest-build-provenance`. The default stays
  `false`, so private Free-plan callers are unchanged.
- `common-release` takes an `environment` input so a caller can run the
  job in a tag-restricted GitHub Environment (REL-PUB-004).

## [5.7.0] - 2026-10-31

### Added

- `common-release` takes `release_artifact` and `release_files`. A caller
  uploads the artifact in an earlier job of the same run. The release
  attaches those files and a `.sha256` checksum for each one.

## [5.6.2] - 2026-10-28

### Changed

- Reusable job-container defaults and the scheduled rescan pin the 5.6.1
  linux/amd64 manifests. ci-lint Debian
  `sha256:f9001c4c8726f72107545094237d4fc0592baca023cfa299a532634666d88111`.
  ci-lint Alpine
  `sha256:207ab77b5ced7d067cb03f7ad6a135a30cf60dfc4a0ed417f61589a7f3d48fc0`.
  ci-supply-chain Debian
  `sha256:dc83deb4465d5989a03b14ccabef46c3f3426231048b962c69b8e434a7200d48`.
  ci-supply-chain Alpine
  `sha256:7bbd542d5971594f6192da0ed0c49e29fc0c58328333d0920ab3143a2a0e04d3`.
  ci-iac
  `sha256:a42f9816c45cea97a5164835306abe5b4b535d2164cb177e32889d5175b09930`.
  No image republish. Tags 5.6.0 and 5.6.1 are unchanged.

## [5.6.1] - 2026-10-28

### Fixed

- Image callers grant `packages: read` to container-lint and `actions: read`
  to container-scan. Release 5.6.0 died at workflow startup, so it published
  no images. This release publishes them. Tag 5.6.0 is unchanged.

## [5.6.0] - 2026-10-28

### Fixed

- Job-container registry login uses `github.token`. A fine-grained
  `checkout_token` stays on the commondevops checkout and is not the
  GHCR password.
- ci-lint and ci-supply-chain image scans use distinct SARIF categories
  so the two workflows do not share `trivy-posture-debian`.
- Image workflows and Hub description pin containerdevops 6.3.5
  (`c92c83bd4ccb9f0040f11ca9e99bc1b4f50b652e`).

### Changed

- This release republishes ci-lint, ci-supply-chain, and ci-iac so the
  published binaries include go-jose/v4 4.1.6 (CVE-2026-116587). Tags
  `5.4.4` through `5.5.3` stay put.

## [5.5.3] - 2026-10-28

### Fixed

- Reusable defaults are the 5.3.3 digests callers already pull.
  The 5.4.4 and 5.5.0 digests return `manifest unknown` from other
  repositories. In-repo rescans still use the 5.5.0 digests.

## [5.5.2] - 2026-10-28

### Fixed

- Reusable job defaults stay on the 5.4.4 digests. ci-lint and
  ci-supply-chain 5.5.0 are private, and other repositories get
  `manifest unknown` when they pull those digests. The in-repo
  rescan still uses the 5.5.0 digests.

## [5.5.1] - 2026-10-27

### Changed

- Job containers and the published rescans use the 5.5.0 linux/amd64
  digests. ci-lint `sha256:4d96a0235459c9e2cc724a724f42008dcdc3294940c57edb8b33b11e38efddba`.
  ci-supply-chain Debian `sha256:b43eb3a99bc4c2003eb64ef5d6d0cdcbbc22d78904aa6b24d76ad0426035a7f6`.
  ci-supply-chain Alpine `sha256:418d50c4ac06a0b913f00f63f228f8df219584b13f3d55502b8f94a14c410b87`.
  ci-iac `sha256:48976387ca78d6dea75d9d5a3ab26be0e738f9bb2d946de31c4ab4f7c433165f`.
- Hub latest rows match the 5.5.0 indexes. The 5.5.0 release uploaded
  fresh image posture. Older tag alerts stay until they are dismissed.

## [5.5.0] - 2026-10-27

### Changed

- ci-lint, ci-supply-chain, and ci-iac build on Go 1.27. trivy is 0.76.1
  and grype is 0.121.0. grant's build adds x/crypto 0.57.0 and x/mod 0.41.0.
- semgrep stays on mcp 1.29.0. The 2.x lock from Dependabot does not install.
- markdownlint-cli2 is 0.24.0. The high and moderate npm alerts clear.
  Four low alerts remain inside that tool.
- Published rescans use the 5.4.4 linux/amd64 images, including ci-iac,
  through containerdevops 6.3.5. Callers grant `actions: read`.
- A called reusable no longer joins the dispatch concurrency group.
- README names github-scaffold 1.10.2. The guardrail approval link is
  methodologies 1.9.2.

### Fixed

- Tools installed into `~/.local/bin` on a public job image are added to
  `GITHUB_PATH`, so later steps can run them. `pip install --user` sets
  `PIP_BREAK_SYSTEM_PACKAGES` because Ubuntu 24.04 pip is externally
  managed.
- Job containers for infra lint, secrets, and supply-chain authenticate
  with `checkout_token` when a caller passes one. The caller's
  `GITHUB_TOKEN` cannot pull this repo's private images. A caller that
  still cannot pull them passes a public `container_image`.
  `mount_runner_git` stays on for the private image, which has no git,
  and off when the image already has bash and git. Job `run` steps
  use `bash`, because a container's default shell is `sh`. The default
  image stays the private linux/amd64 digest.
- `common-infra-lint` and `common-secrets-sast` pin the 5.4.4
  ci-lint linux/amd64 digest. `common-supply-chain` pins the 5.4.4
  Debian linux/amd64 digest, because the Alpine image has no bash.
  A `container:` image must be that manifest. The 5.3.3 digests those
  workflows still named are no longer on GHCR.

## [5.4.4] - 2026-10-23

### Changed

- Self-CI runs shfmt (SHELL-LINT-002). Scripts under `scripts/` are
  formatted with shfmt's default (tabs).
- Dependabot pip entries for `/scripts`, `/docker/ci-lint`, and
  `/docker/ci-iac` stay off the git registry. Attaching `github-private`
  makes the pip graph update fail with `unexpected_external_code`.
- Hub and GHCR examples pin ci-lint and ci-supply-chain 5.3.3 digests.
  ci-iac is documented as published with 5.4.1.
- grype and grant Trivy ignores are re-triaged to 2026-11-22. Grant has
  no release after 0.6.8. Grype 0.121.0 and Trivy 0.76.1 exist upstream
  and belong on the next image cut, not a workflow-only tag.
- github-scaffold submodule is 1.10.2. Synced agent files were already
  current, so the tree diff is the gitlink.
- Refresh DHI base digests in the ci-lint, ci-supply-chain, and ci-iac
  Dockerfiles. The previous python digest was past the 30-day age gate
  (DOCKER-BUILD-006). This release republishes the images. Grype and Trivy
  stay on the binaries already in the image until the next cut.
- CI-032 records the active default-branch ruleset. The repository still
  returns to private, where that ruleset cannot be enforced.

## [5.4.3] - 2026-10-23

### Changed

- Pin guardrails **1.13.1** (`1945211a`). 1.13.0 adds the Kotlin ABI check.
  There is no Kotlin consumer here. 1.13.1 only moves common-doc-verify to
  the 5.4.1 SHA this repo already tags.
- `common-infra-lint`, `common-secrets-sast`, and `common-supply-chain` pull
  private `ghcr.io/pirlruc` job containers with `packages: read` and
  `container.credentials` (CMN-PRIV-001). A caller of those workflows grants
  `packages: read`. The published images have no git, so the job mounts the
  runner's git and the libcurl-gnutls libraries `git-remote-https` needs.
  The script checkout is a full tree; sparse checkout fails in that container.
  OpenTofu and SOPS stay on the runner
  and log in with `docker`, because those jobs need the Docker daemon.
- Hub Overviews update on a push to `main` when `docs/docker-hub*.md`
  changes. That path does not publish an image.

## [5.4.2] - 2026-10-23

### Changed

- Record the `ci-iac` digest from the 5.4.1 release publish. `latest` moved.

## [5.4.1] - 2026-10-23

### Changed

- Image callers pin containerdevops **6.3.0**.
- Record the published `ci-iac` 5.4.0 digest in the Hub and Packages docs.
- `common-token-audit` accepts `containerdevops_token` so a caller can audit
  `CONTAINERDEVOPS_READ_TOKEN` without a Scorecard PAT.

## [5.4.0] - 2026-10-23

### Added

- `ci-iac` image (Debian) with OpenTofu 1.13.2, tflint 0.65.0, sops 3.13.3,
  age 1.3.2, and ansible-lint 26.10.1. These tools stay off `ci-lint`.
- `common-tofu-verify.yml` and `common-sops-verify.yml` run from that image.
  The SOPS job does not receive an Age private key and does not decrypt.
- `common-pins-verify.yml` and `common-threshold-drift.yml`.

### Changed

- Vendored supply-chain `license_deny_list` matches guardrails 1.12.0.
- README lists `common-ansible-verify` and `common-token-audit`.

## [5.3.4] - 2026-10-12

### Fixed

- `common-scaffold-verify` requests `issues: read` so the done-versus-open
  check can list issues. Callers that only granted `contents: read` got
  HTTP 403 from that step.

## [5.3.3] - 2026-10-06

### Fixed

- `common-secrets-sast` and `common-supply-chain` grant, at workflow level,
  the permissions their jobs request. An empty set made every caller that
  nests them fail at startup with zero jobs.

### Changed

- Close CMN-CVE-001. actionlint and grant were rebuilt on Go 1.26.8 in 5.3.0.
  Module CVEs stay ignored until upstream ships.

## [5.3.2] - 2026-10-02

### Changed

- Pin guardrails **1.10.0**. Retire SC-DEP-003: the 1.10.0 carve-out covers
  a Dependabot ignore that holds Python at the PY-RUN-003 pin until 2027-04.

## [5.3.1] - 2026-10-02

### Changed

- Record the published 5.3.0 image digests. Debian owns unsuffixed
  `ci-lint` tags. Alpine still owns unsuffixed `ci-supply-chain` tags.

## [5.3.0] - 2026-10-02

### Changed

- Recompile `scripts/requirements.txt` from semgrep 1.179.0. That release
  requires PyJWT >= 2.15, so the lock is now PyJWT 2.15.1 (CMN-CVE-001-T3).
  mcp stays 1.29.0 and urllib3 stays 2.8.0. ci-lint no longer overrides
  PyJWT or urllib3 at image build time.
- Debian owns unsuffixed `ci-lint` tags. semgrep 1.179.0 has no musllinux
  wheel, so the Alpine variant ships zizmor and yamllint but not semgrep.
- Rebuild actionlint v1.7.12 and grant v0.6.8 from their release commits on
  DHI Go 1.26.8. Stdlib HIGH findings clear. Grant module CVEs stay ignored
  with `expired_at: 2026-11-01` (amended CMN-CVE-001). hadolint is 2.15.1.
  ci-lint Python tools install from a hashed lock (zizmor 1.30.1, yamllint
  1.38.0).
- Image callers pin containerdevops `2ad052e69d2587cdaf8ccac59b9dae5c60f5560b`
  (provenance `mode=max` and sbom on without `sign`). SC-PROV-001 is retired.
- Strip setuid and setgid bits in the final image. Debian ci-lint ships
  `/usr/sbin/unix_chkpwd` setuid, which failed the structure test.
- `common-token-audit.yml` checks PAT expiry (90 days, warn at 7). Scaffold
  verify installs PyYAML from a hashed lock. Ansible verify requires
  `--hash` lines. Reusable workflows set concurrency that cancels only on
  `workflow_dispatch`. `common-secrets-sast` and `common-infra-lint` take
  `concurrency_suffix` so several calls in one run do not share a group.

## [5.2.6] - 2026-10-01

### Changed

- Image callers pin containerdevops **6.1.0**
  (`edef9c8413363c46dcb276f5188a033d9fc6fd4e`). That release writes the
  BuildKit cache only on the default branch.
- `scripts/requirements.txt` is recompiled from semgrep 1.178.0, which pins
  mcp 1.29.0, plus urllib3 2.8.0. PyJWT stays 2.13.0 because semgrep declares
  `pyjwt~=2.13.0`; 2.14.0 does not install beside it. The image still overrides
  PyJWT at build time. CMN-CVE-001 tracks the lock bump.
- The artifact sweep deletes Actions caches on pull-request and tag refs.
  Tag only. No GitHub Release, so the images are not republished.

## [5.2.5] - 2026-10-01

### Changed

- Write 5.2.4 alpine and debian digests into rescan, Hub/Packages pages, and
  `check-ci-docker.sh`. Tag only. No GitHub Release, so the images are not
  republished.

## [5.2.4] - 2026-10-01

### Changed

- Refresh DHI syft 1.52.0, grype 0.119.0, trivy 0.74.0, and gitleaks donors.
  Those binaries are built with Go 1.26.8 and drop their fixable HIGH findings.
  grant 0.6.8 and actionlint 1.7.12 are still the latest releases.
- Pin the Debian DHI Python base that ships OpenSSL `3.5.7-1~deb13u3`.

## [5.2.3] - 2026-09-30

### Changed

- Write 5.2.2 alpine and debian digests into rescan, Hub/Packages pages, and
  `check-ci-docker.sh`. Tag only. No GitHub Release, so the images are not
  republished.

## [5.2.2] - 2026-09-30

### Changed

- Refresh the DHI Python 3.13 base digests. The Alpine digest has no HIGH or
  CRITICAL OS findings, which clears expat CVE-2026-93990. Debian openssl
  HIGH remains: the newest DHI digest still does not ship deb13u3.

## [5.2.1] - 2026-09-30

### Changed

- Write 5.2.0 alpine and debian digests into rescan, Hub/Packages pages, and
  `check-ci-docker.sh`. Tag only. No GitHub Release, so the images are not
  republished.

## [5.2.0] - 2026-09-30

### Added

- `common-infra-lint` reads `shellcheck_failure_threshold` and
  `hadolint_failure_threshold` and fails closed when the key is missing.
  `run_shfmt` runs `shfmt --diff` (off by default).
- `common-doc-verify` can run markdownlint-cli2 and lychee. YAML and link
  scripts fall back to `.github/scaffold/scripts/`.
- `common-scaffold-verify` runs on Dependabot pull requests. The done-vs-open
  lookup is skipped there and is token-optional otherwise.
- `common-ansible-verify` for yamllint, ansible-lint, and Molecule.
- `semgrep_config` on `common-secrets-sast` (default `auto`).
- Deviations CI-032, REL-PUB-004, and SC-DEP-003 (Python stays on 3.13 until
  2027-04).

### Changed

- `docs/guardrails` tag **1.9.0** (`16a2c95c…`); `.github/scaffold` tag **1.8.0**
  (`ac9059fd…`). Decision links cite methodologies **1.8.0**.
- CI-024 uses `github.event.pull_request.user.login`.
- codeql-action upload-sarif **4.38.1**. Supply-chain result artifacts keep
  1 day. The sweeper also deletes `*.dockerbuild`.
- Debian image lint sets `run_secrets_scan: true`. Scans skip the
  `_commondevops` script checkout.
- containerdevops callers pin **6.0.1** (`c01b12a9…`).

## [5.1.2] - 2026-09-15

### Changed

- Write 5.1.1 alpine/debian Hub digests into published rescans, Hub/Packages
  pages, and `check-ci-docker.sh`. No GitHub Release (does not republish images).

## [5.1.1] - 2026-09-15

### Changed

- Nested [containerdevops](https://github.com/pirlruc/containerdevops) pin is
  **5.0.2** (`32384866e5669dbde8bdecde153a6ae6ead728ed`) for image callers and
  published rescans (`handoff_package` + `digest`).
- Scheduled rescans pin `ci-lint:5.1.0@sha256:fc7d91c3…` and
  `ci-supply-chain:5.1.0@sha256:1bbe1ff6…` (was `ci-lint:4.0.0` /
  `ci-supply-chain:3.0.0`). Hub / GHCR docs target **5.1.1**; 5.1.0 alpine/debian
  digests are recorded as the previous immutable tags until 5.1.2 writeback.
- `scripts/check-ci-docker.sh` default image is the 5.1.0 Alpine digest.

## [5.1.0] - 2026-09-14

### Breaking

- Image callers pin [containerdevops 5.0.1](https://github.com/pirlruc/containerdevops)
  (`2f33d910dbaf5bc0a9b5d6cabc56037a43077ebd`). Build jobs need
  `packages: write` and compose scan/publish refs from `handoff_package` +
  `digest` (`image_ref` is secret-masked when the Hub username equals the
  owner). Image tarballs are no longer the default handoff. Do not pin 5.0.0
  (`f5a3a632…`).

### Added

- Root CHANGELOG (REL-CHG-001). SC-SIGN-001 / SC-PROV-001 recorded for unsigned
  private publish.
- PR-only GHCR `ci-run-*` cleanup on `ci-lint` / `ci-supply-chain` image
  workflows. Scheduled `artifact-sweep.yml` for leftover `container-image*`
  artifacts.
- `common-scaffold-verify.yml` collect-then-fail aggregate gate.

### Fixed

- Local `run_zizmor` loads `.github/config/zizmor.yml` when present (parity
  with Actions).
- Alpine image lint runs secrets scan.
- `common-supply-chain.yml` reads `vuln_fail_on_severity` from the vendored
  thresholds instead of hardcoding HIGH.
- Debian Dockerfiles purge `-dev` packages only when `dpkg-query` shows them
  installed (no `|| true`).
- Token-free `pins` job runs on Dependabot PRs.

### Changed

- Host and image zizmor pins are exact `1.29.0` (was `>=1.0`).
- Hub / GHCR docs for `ci-lint` and `ci-supply-chain` target **5.1.0**.

## [5.0.0] - 2026-09-14

See GitHub Release notes for 5.0.0 (guardrails 1.6.0, fail-closed gates).
