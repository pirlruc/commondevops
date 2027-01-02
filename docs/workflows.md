# Reusable workflows

All workflows support `workflow_call` and `workflow_dispatch`. Top-level
`permissions: {}` (CI-025); jobs grant least privilege. A job that needs an
Actions secret skips or degrades when
`github.event.pull_request.user.login == 'dependabot[bot]'` (CI-024). Do not
use `github.actor`. `push` workflows stay on `main`, not `dependabot/**`.
Nested script checkout uses
`actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1) with
`persist-credentials: false`.

Shared inputs:

| Input | Type | Default | Notes |
|-------|------|---------|-------|
| `blocking` | bool | `false` | `false` → `continue-on-error` (advisory) |
| `working_directory` | string | `.` | Where applicable |
| `scripts_ref` | string | `""` | Must match caller `uses:` SHA; falls back to `github.sha` |
| `runs_on` | string | `"ubuntu-24.04"` | JSON value for `runs-on`. A JSON array selects a self-hosted runner. The hosted default stays a versioned label (CI-043). |
| `checkout_token` (secret) | string | — | PAT with `contents:read` on `pirlruc/commondevops` for private cross-repo callers |

## Dependabot pull requests

`common-policy`, `common-tofu-verify` and `common-sops-verify` run on a
Dependabot pull request and leave out only the step whose secret is missing,
with a notice and a line in the job summary (CI-024). `common-policy` leaves out
the scanner ignore dates without `guardrails_token`. The tofu and SOPS checks
are left out only when the job token cannot pull the `ci-iac` image, which then
needs `container_token`; `host_mode` SOPS needs no secret.

`common-secrets-sast`, `common-infra-lint` and `common-supply-chain` also run on a Dependabot pull
request (CMN-DEPBOTSKIP-001), so most callers need no `if:` for the author.
Dependabot gets no Actions secrets, so on such a run:

- The registry login uses the job token instead of `container_token`. That
  pulls a public image, and a GHCR package that grants the caller repository
  read access.
- The scripts checkout uses the job token instead of `checkout_token`. That
  works while this repository is public.
- The job summary says so.

The job still skips a Dependabot run when `container_image` starts with
`ghcr.io/pirlruc/`, the default included: that private package can be pulled
only with `container_token`, so the run would fail before its first step. A
caller that wants its Dependabot pull requests scanned passes a public image,
as guardrails, methodologies and github-scaffold do, and needs no `if:` of its
own.

## Caller permission matrix

Reusable workflows cannot escalate (CI-031). Grant these on the **caller job**
or the reusable job fails at startup with no useful callee message.

| Workflow | Caller job `permissions:` |
|----------|---------------------------|
| `common-infra-lint.yml` | `contents: read`, `packages: read` |
| `common-doc-verify.yml` | `contents: read` |
| `common-scaffold-verify.yml` | `contents: read`, `issues: read` |
| `common-secrets-sast.yml` | `contents: read`, `packages: read` |
| `common-ansible-verify.yml` | `contents: read` |
| `common-token-audit.yml` | none (the job sets no token scopes) |
| `common-tofu-verify.yml` | `contents: read`, `packages: read` |
| `common-sops-verify.yml` | `contents: read`, `packages: read` |
| `common-dependency-review.yml` | `contents: read`, `pull-requests: read` |
| `common-pins-verify.yml` | `contents: read` |
| `common-buf.yml` | `contents: read` |
| `common-swift.yml` | `contents: read` |
| `common-ios-xcode.yml` | `contents: read` |
| `common-tla-verify.yml` | `contents: read` |
| `common-openapi-diff.yml` | `contents: read` |
| `common-scope-audit.yml` | `contents: read` |
| `common-dco.yml` | `contents: read` |
| `common-suppression-diff.yml` | `contents: read` |
| `common-codeql.yml` | `contents: read`, `actions: read`, `security-events: write` |
| `common-dependabot-metadata.yml` | `contents: read`, `pull-requests: read` |
| `common-threshold-drift.yml` | `contents: read` |
| `common-policy.yml` | `contents: read`, `actions: read` |
| `common-deviation-reminder.yml` | `contents: read`, `issues: write` |
| `common-main-health.yml` | `contents: read`, `issues: write` |
| `common-green-main.yml` | `contents: read`, `actions: read` |
| `common-eol-watch.yml` | `contents: read`, `issues: write` |
| `common-scan-upload.yml` | `contents: read`, `actions: read`, `id-token: write` |
| `common-guardrails-report.yml` | `contents: read`, `id-token: write` |
| `common-fleet-liveness.yml` | `contents: read` |
| `common-image-guard.yml` | `pull-requests: read` |
| `common-version-preflight.yml` | `contents: read` |
| `common-release-rehearsal.yml` | `contents: read` |
| `common-release-verify.yml` | `contents: read`, `packages: read`, `attestations: read` |
| `common-client-contract.yml` | `contents: read` |
| `common-tenant-outsider.yml` | `contents: read` |
| `common-hermetic-tests.yml` | `contents: read` |
| `common-secret-leak.yml` | `contents: read`, `packages: read` |
| `common-migration.yml` | `contents: read` |
| `common-restore-check.yml` | `contents: read` |
| `common-canary.yml` | `contents: read` |
| `common-python-scripts-test.yml` | `contents: read` |
| `common-config-lint.yml` | `contents: read` |
| `common-supply-chain.yml` | `contents: read`, `actions: read`, `security-events: write` |
| `common-scorecard.yml` | `contents: read`, `security-events: write`, `id-token: write` |
| `common-release.yml` | `contents: write` |
| `common-release-sign.yml` | `contents: write`, `id-token: write`, `attestations: write` |
| `common-release-digests.yml` | `contents: write`, `packages: read` |
| `ops-repo-ci.yml` | `contents: read`, `packages: read`, `actions: read` (for Scorecard and `check_schedule_liveness`), `security-events: write`, `id-token: write` |
| `devops-security-orchestrator.yml` | `contents: read`, `packages: read`, `actions: read`, `security-events: write`, `id-token: write` |
| `ci-lint-image.yml` / `ci-supply-chain-image.yml` / `ci-iac-image.yml` | `contents: read`; `packages: write` on build; `packages: read` on scan; `packages: write` on publish |

GHCR visibility and Actions package access cannot be set via API. The dispatch-only helper
[`.github/workflows/ghcr-package-visibility.yml`](../.github/workflows/ghcr-package-visibility.yml)
prints the GitHub UI steps.

---

## `common-infra-lint.yml`

Runs **actionlint**, **shellcheck**, **hadolint**, **zizmor** on `ubuntu-24.04`
via `scripts/install-common-tools.sh` (host path). Prefer running the same
commands inside `ghcr.io/pirlruc/ci-lint` for version lockstep.

| Input | Default | Notes |
|-------|---------|-------|
| `shell_scripts` | `""` | Space-separated / glob; empty → `scripts/*.sh` |
| `dockerfiles` | `""` | Empty → `docker/**/Dockerfile` |
| `run_yamllint` | `false` | Run `yamllint` on `yamllint_paths` |
| `yamllint_paths` | `"."` | Space-separated paths for `yamllint` |

The zizmor report is kept for one day (CI-041) as `zizmor.sarif` in the artifact
`common-infra-lint-results`, also when zizmor has a finding. `concurrency_suffix`
is added to the name: pass it when one run calls this workflow twice.

---

## `common-doc-verify.yml`

Documentation-repo checks on `ubuntu-24.04`. Inline steps are POSIX `sh`.
Needs `contents: read`. Cross-repo callers pass `checkout_token` and matching
`scripts_ref` (same contract as `common-infra-lint.yml`).

`blocking` is `false` by default, so findings do not fail the job. A call with
`blocking: false` or without the input prints a warning. The next major release
blocks by default, so set `blocking` in each call (CMN-BLOCKDEF-001).
This workflow needs no job image.

YAML parse, link lint and the Dependabot policy use **the caller's** scripts
(`validate-yaml.py`, `lint-doc-links.py`, `check-dependabot-from.py`), vendored
or from its `.github/scaffold` submodule. A missing script fails the job
(CI-035). This workflow does not clone sibling repos.

Ruff is installed in a job-local venv from `python_requirements` when that input
is set, otherwise from this repo's hash-locked `scripts/requirements.txt`.
Empty path inputs skip that tool. `scripts_dir` is the caller directory that
holds `validate-yaml.py`, `lint-doc-links.py` and `check-dependabot-from.py`.
Empty keeps the `scripts/`
then `.github/scaffold/scripts/` search.

| Input | Default | Notes |
|-------|---------|-------|
| `shell_scripts` | `""` | Space-separated / glob; empty → skip shellcheck |
| `ruff_paths` | `""` | Space-separated / glob; empty → skip ruff |
| `yaml_files` | `""` | Space-separated paths passed to `validate-yaml.py` |
| `yaml_globs` | `""` | Space-separated patterns passed as `--glob` (Python expands them) |
| `run_link_lint` | `false` | Run `lint-doc-links.py` from `scripts_dir`, then `scripts/` |
| `pinned_link_lint` | `false` | With `run_link_lint`, run the linter of the pinned commondevops revision instead of the caller's copy |
| `run_hygiene` | `false` | Machine-local paths and links outside the allowlist |
| `hygiene_owners` | `""` | Comma-separated GitHub owners whose links are policed |
| `hygiene_allowed_repos` | `""` | Comma-separated `owner/repo` globs that may be linked |
| `hygiene_exclude` | changelog, issues, handoff, `docs/guardrails/**` | Paths the hygiene check skips |
| `run_dependabot_policy` | `false` | Check `.github/dependabot.yml` with `check-dependabot-from.py`. The next major release defaults to `true` |
| `scripts_dir` | `""` | Directory of the caller's YAML, link and Dependabot scripts |
| `python_requirements` | `""` | Hash-locked requirements used for ruff, YAML parse and the Dependabot policy |

With `run_dependabot_policy: true` the job runs `check-dependabot-from.py` on the
caller root (SC-DEP-001, SC-DEP-003, SC-DEP-006). It takes the first copy in
`scripts_dir`, `scripts/`, and then `.github/scaffold/scripts/`, which needs
`scaffold_token` when the submodule is private. `dependabot_registries.py` next to
that copy runs too: with `.gitmodules`, every entry attaches a git registry
(SC-DEP-005, GS-DEP-REGPIP-001). Without that file the log says so in a notice.
Both scripts import the other `dependabot_*.py` modules next to them and need
PyYAML, so a `python_requirements` file has to pin it. A caller without
`.github/dependabot.yml` gets a notice.

The cooldown floor is `dependency_update_cooldown_days` of
`docs/guardrails/supply-chain/profile.thresholds.yml`. This job does not check
the guardrails out, so without that file it copies in commondevops's
`scripts/supply-chain.profile.thresholds.yml` and says so in a notice.

github-scaffold 1.25.4 reads `exclude-newer` only from the root `pyproject.toml`.
A `uv` entry of a sub-folder therefore does not have to wait a day longer than
the `exclude-newer` of that folder.

The linter of this repository is the github-scaffold one (DOC-LINT-001): a link of
a `.md` file resolves from the folder of its file, and only an `.mdc` rule falls
back to the repository root. A link that leaves the repository or names an
absolute path fails. Code fences are skipped, inline code is not.

With `pinned_link_lint: true` the caller needs no copy of `lint-doc-links.py`.
Run the same linter locally from a checkout of commondevops at the pinned
revision:

```bash
python3 <commondevops>/scripts/lint-doc-links.py --root .
```

A caller whose scripts live in a private `.github/scaffold` submodule passes the
secret `scaffold_token` (contents read on `pirlruc/github-scaffold`). The job then
checks the scaffold out at the commit that the caller pins, and the hygiene check
leaves it out. Without the secret, a step that needs a scaffold script fails and
names the secret. Dependabot runs read only the Dependabot secrets: without it there,
only the steps that need a scaffold script are left out, with a notice (CI-024).

Doc repos still need `COMMONDEVOPS_READ_TOKEN` to fetch this private reusable
and its `scripts/`. Ship the workflow first; wire callers after the token exists.

Pin `uses:` and `scripts_ref` to the same commit (CI-018).

---

## `common-scaffold-verify.yml`

Thin github-scaffold checks. Does **not** require `GUARDRAILS_READ_TOKEN`.
Needs `contents: read`. Fetches tags so `git describe` works on PRs.

| Check | When it runs |
|-------|----------------|
| `python3 scripts/issues-sync.py --yaml docs/issues.yml --validate-only` | `scripts/issues-sync.py` and `docs/issues.yml` exist |
| `SCAFFOLD_REF` default equals `git describe --tags --abbrev=0` | `scripts/setup-library-submodules.sh` exists |

`orphans` (`warn` by default, `fail` in the next major release) sets what an
open Epic or Task issue that `docs/issues.yml` does not own does. `fail` needs
an `issues-sync.py` with `--fail-on-orphans`, else it gives a notice and the
warning; like every gate it follows `blocking`. Reminder issues carry no Epic
or Task id and are not orphans.
`sync_wait_minutes` (default 10, at most 20) is the time that a push to the
default branch waits for `issues-sync.py`. An item that `docs/issues.yml` marks
as done and that is still open on GitHub after that time fails the job.

Pin `uses:` and `scripts_ref` to the same commit (CI-018).

---

## `common-secrets-sast.yml`

| Step | Tool |
|`blocking` is `false` by default, so findings do not fail the job. A call with
`blocking: false` or without the input prints a warning. The next major release
blocks by default, so set `blocking` in each call (CMN-BLOCKDEF-001).

The job image is the private package `ghcr.io/pirlruc/ci-lint`. The runner pulls it
with `container_token` (`read:packages`), or with the job token when the package
grants the calling repository read access; without either the job stops with
`manifest unknown`. To run the same image locally, use the `docker pull` line of
[docker-hub-ci-lint.md](docker-hub-ci-lint.md), which needs no login.

------|------|
| Secrets | gitleaks (`--config .gitleaks.toml` when present) |
| SAST | semgrep `1.178.0` (`--config auto`, plus `.semgrep.yml` when present) |

Needs `contents: read` and `packages: read`. It uploads redacted JSON, not
SARIF, so it does not need `security-events: write`. Full history checkout
for gitleaks ranges. Prefer `ghcr.io/pirlruc/ci-lint` for the same toolset.

---

## `common-supply-chain.yml`

| Step | Artifact / gate |
|------|-----------------|
| Syft | `scan-results/sbom-cdx.json` + `sbom-spdx.json` |
| Grype | Fail on high (advisory when `blocking: false`) |
| Trivy fs | HIGH/CRITICAL + SARIF upload |
| License | **grant** (default) or `scripts/license_gate.py` (`license_engine`) |

| Input | Default | Notes |
|-------|---------|-------|
| `sbom_path` | `""` | CycloneDX JSON file that is scanned instead of the directory |
| `sbom_artifact` | `""` | Artifact of an earlier job of the same run that has the file |
| `license_deny_list` | `"[]"` | JSON array string for `spdx-deny` |
| `license_engine` | `grant` | `grant` or `spdx-deny`. `spdx-deny` reads the concluded and the declared license of each package, and fails without an SBOM |
| `license_own_package` | `""` | Exact name of the caller's own package, which `spdx-deny` leaves out (SC-LIC-005). The job summary names it. A pattern, or a name that is not in the SBOM, fails |
| `license_allow_list` | vendored | Grant patterns in `scripts/supply-chain.profile.thresholds.yml` (SC-LIC-001) |

A directory scan does not see what Gradle, Cargo, or vcpkg resolved. Let the build
write a CycloneDX file, upload it, and pass its name. Grype, Trivy, and the license
gate then read that file, with the same versions and thresholds:

```yaml
  supply-chain:
    needs: build
    uses: pirlruc/commondevops/.github/workflows/common-supply-chain.yml@<sha>
    with:
      scripts_ref: <sha>
      sbom_artifact: sbom
      sbom_path: bom.json
```

The job fails, also with `blocking: false`, when the artifact or the file is missing,
when it is not CycloneDX JSON, or when no component has a package URL (CI-035). A
library without one is named in a warning, because no scanner can match it. The caller
answers for the completeness of the file.

`blocking` is `false` by default, so findings do not fail the job. A call with
`blocking: false` or without the input prints a warning. The next major release
blocks by default, so set `blocking` in each call (CMN-BLOCKDEF-001).

The job image is the private package `ghcr.io/pirlruc/ci-supply-chain`. The runner pulls it
with `container_token` (`read:packages`), or with the job token when the package
grants the calling repository read access; without either the job stops with
`manifest unknown`. To run the same image locally, use the `docker pull` line of
[docker-hub-ci-supply-chain.md](docker-hub-ci-supply-chain.md), which needs no login.

Thresholds are **vendored** at `scripts/supply-chain.profile.thresholds.yml`
(not `docs/guardrails/…` — the submodule is often deinitialized for consumers).

Guardrail IDs: SC-SBOM-*, SC-LIC-*, language-local SEC for Trivy/Grype as applicable.
Prefer `ghcr.io/pirlruc/ci-supply-chain` for the scanner binaries.

---

## `common-codeql.yml`

CodeQL for the languages the caller names. `runs_on` defaults to `ubuntu-24.04`.
Set `run_codeql` false when the repository has no code scanning. It also runs on a
Dependabot pull request: it needs no secret, and code scanning accepts the results
of a `pull_request` run.

| Input | Default |
|-------|---------|
| `languages` | required, for example `actions` |
| `queries` | `security-extended` |
| `run_codeql` | `true` |
| `runs_on` | `"ubuntu-24.04"` |

Caller permissions: `contents: read`, `actions: read`, `security-events: write`.

---

## `common-scorecard.yml`

OpenSSF Scorecard (`ossf/scorecard-action` v2.5.0, SHA `fa7117db`). Skips forks and Dependabot.
Permissions: `security-events: write`, `id-token: write`.

| Input | Default |
|-------|---------|
| `blocking` | `false` |
| `publish_results` | `true` |

The reusable secret is **`repo_token`**. Callers map their repo secret
(`SCORECARD_TOKEN`, classic PAT, `repo` scope) into `secrets.repo_token`.
Private Free-plan repos stay advisory when `blocking` is false; without
`repo_token`, Scorecard cannot list commits on private repos.

---

## `common-release.yml`

| Input | Default | Notes |
|-------|---------|-------|
| `tag` | (required) | Must match `vMAJOR.MINOR.PATCH…` and exist |
| `attach_sbom` | `false` | Downloads `sbom_artifact` when true |
| `sign` | `false` | Must stay false. Signing is `common-release-sign.yml`. A true value fails the job. |
| `runs_on` | `"ubuntu-24.04"` | JSON value for `runs-on`. |
| `environment` | empty | GitHub Environment for the release job. Empty runs with no environment. A tag-restricted environment holds the publish secrets (REL-PUB-004). |
| `release_artifact` | empty | Artifact uploaded earlier in the same run. Each file is attached with a `.sha256` checksum (REL-PUB-003). |
| `release_files` | empty | Newline-separated paths or basenames inside that artifact. Empty attaches every file. |
| `update_existing` | `false` | Upload the files to a release that already exists for the tag, or create it when it does not. A published asset is never replaced: the job fails. |

| Secret | Required | Notes |
|--------|----------|-------|
| `release_token` | Recommended | PAT with `contents:write`. Prefer over `github.token` so the published release fires `on: release` workflows (GITHUB_TOKEN-created releases do not). |

Permissions: `contents: write` only. GitHub checks every job permission at
startup, including a job that `if:` would skip, so signing is a separate
workflow. Callers that sign use
[`common-release-sign.yml`](../.github/workflows/common-release-sign.yml) and
grant `contents: write`, `id-token: write`, and `attestations: write`. That
workflow runs the same release steps, then keyless `cosign sign-blob` and
`actions/attest-build-provenance`. It needs a public repository.

## `common-release-sign.yml`

The inputs of `common-release.yml`, and the ones below. `sign` defaults to true. `runs_on` is the
same JSON runner input. Caller job permissions are `contents: write`,
`id-token: write`, and `attestations: write`.

| Input | Default | Notes |
|-------|---------|-------|
| `static_files` | empty | Newline-separated tracked files of the caller at the tag. A path that is missing or not tracked fails. |
| `generate_sbom` | `false` | Attach a CycloneDX and an SPDX SBOM of the tagged tree, made with syft. |
| `attest` | `true` | GitHub provenance attestation. Set `false` in a private repository, where GitHub does not offer it. Cosign signatures stay, and their certificate names the repository in a public log. |
| `scripts_ref` | empty | Deprecated and ignored, with a warning. The scripts come from the commit of the called workflow. Removed in the next major release. |

Before it publishes, the job verifies each signature and the provenance
(SC-SIGN-004). A consumer runs the same check. The certificate names this
workflow, and the repository extension names the caller:

```bash
cosign verify-blob --bundle <file>.sigstore.json \
  --certificate-identity-regexp '^https://github\.com/pirlruc/commondevops/\.github/workflows/common-release-sign\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-github-workflow-repository <owner>/<repo> <file>
gh attestation verify <file> --repo <owner>/<repo> \
  --signer-workflow pirlruc/commondevops/.github/workflows/common-release-sign.yml
```

### Signed files and image digests in one release

One tag-push workflow can create the release and then add the digest table with
`github.token`. No PAT is needed, because no second workflow has to start:

1. Build and publish the images.
2. Call `common-release-sign.yml` with `tag: ${{ github.ref_name }}`.
3. Call `common-release-digests.yml` in a job that `needs:` both.

A workflow that starts on `release: published` passes `update_existing: true` to
`common-release-sign.yml` instead, because the release exists.

## `common-release-digests.yml`

Appends index and platform digest tables to a GitHub Release on
`release: published`, or on a tag push after an earlier job created the release
(REL-PUB-005). Runs inline with no repository checkout so
the `uses:` pin is the only revision that runs with the release token. Fails
closed on any other event and rejects image refs outside
`ghcr.io/<owner>/`. Caller job permissions are `contents: write` and
`packages: read` (CI-031).

Writes one section per image repository (`## Image digests: <ghcr repo without tag>`),
grouping multiple tags of the same repository (for example Debian and `-alpine`)
under one heading. Rewrites strip only the sections owned by the current run plus
any legacy bare `## Image digests` section, then re-read and retry after
`gh release edit` to recover from concurrent sibling writers.

| Input | Default | Notes |
|-------|---------|-------|
| `images` | (required) | Space-separated `ghcr.io/<owner>/…:<tag>` image refs to inspect |
| `scripts_ref` | `""` | Deprecated and ignored. Emits a warning when non-empty; removed in the next major release |

---

## `ci-lint-image.yml` / `ci-supply-chain-image.yml` (callers)

Thin callers into containerdevops for lint/build/scan/publish of
`docker/ci-lint` and `docker/ci-supply-chain`. Secrets:
`CONTAINERDEVOPS_READ_TOKEN`, `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`.
`dhi_login: true`. `size_class: ci_toolchain` (DOCKER-PERF-002,
`ci_image_max_size_mb` 2000). Optional Hub push via `dockerhub_image`. Caller must grant `packages: write` on
the build job (GHCR digest handoff). Scan composes
`ghcr.io/<owner>/<handoff_package>@<digest>` (not `image_ref`).

Trivy ignorefile contract (containerdevops ≥ `2.2.0`):

| Job | `ignorefile` |
|-----|--------------|
| Blocking `scan` | `docker/ci-lint/.trivyignore.yaml` or `docker/ci-supply-chain/.trivyignore.yaml` |
| Advisory `scan-posture` | `none` (disables caller-root fallback so findings are unfiltered) |

Public package pages:
[docker-hub-ci-lint.md](docker-hub-ci-lint.md) /
[github-packages-ci-lint.md](github-packages-ci-lint.md),
[docker-hub-ci-supply-chain.md](docker-hub-ci-supply-chain.md) /
[github-packages-ci-supply-chain.md](github-packages-ci-supply-chain.md).

Pass `image_title`, `image_description`, `image_documentation`, `image_url`,
`image_vendor`, `dockerhub_readme`, and `dockerhub_short_description` into
containerdevops `container-publish` so OCI labels describe the image (not the
repository) and Hub Overview stays in sync.

Both images publish Debian and Alpine variants with `tag_suffix` `-debian` and
`-alpine`. One variant also sets `tag_alias_unsuffixed: true` and owns
`<version>` and `latest`. From 5.3.0, Debian owns unsuffixed `ci-lint` because
semgrep has no musllinux wheel. Alpine still owns unsuffixed
`ci-supply-chain`. From containerdevops `6.16.0`, `container-image-pipeline.yml`
derives `artifact_name` (`container-image-<image_name>[-alpine]`),
`results_artifact` (`container-scan-results-<image_name>[-alpine]` and
`container-scan-posture-<image_name>[-alpine]`), and `sarif_category`
(`trivy-image-<image_name>[-alpine]` and `trivy-posture-<image_name>[-alpine]`)
from `image_name` (Debian unsuffixed, Alpine `-alpine`), keeping parallel image
workflows and variants distinct without caller overrides.

---

## `devops-ci.yml` (self)

`push` / `pull_request` on `main` plus `workflow_dispatch`. Calls the `common-*`
reusables against this repository (`scripts_ref: ${{ github.sha }}`).

## `devops-security.yml` (scheduled)

Weekly secrets/SAST, supply-chain, Scorecard, token audit, and registry rescans
of the published linux/amd64 images through
[`devops-security-orchestrator.yml`](#devops-security-orchestratoryml) and
containerdevops `container-published-rescan.yml` at 6.28.0
(`46242787982d0d0ada255945672c7884c1480dfc`). The rescan reads the
digests of the newest release that published each image (CI-029). The SARIF categories match the `image_name`-derived
categories uploaded by `container-image-pipeline.yml` at that same commit.

---

## Run the ops jobs of a caller on this machine

`scripts/run-ops-local.sh` reads a caller workflow, resolves each reusable
workflow at the SHA that the caller pins, and runs its steps here. Job images
run in Docker. A caller vendors this one file:

```sh
sh scripts/run-ops-local.sh .github/workflows/ci.yml
sh scripts/run-ops-local.sh .github/workflows/ci.yml --only lint
```

A call with `needs` starts after the jobs that it names. It gets their results and
outputs, so its condition and inputs are those of GitHub. When one of them did not
run here in full, or its output is not known, the call is listed as not run.

The run ends with a list of the jobs that it could not run, and why: a job with
a write scope, a macOS runner, or a language toolchain. Steps that install system packages
or log in to a registry are skipped and named. A second list has the jobs whose
condition is false for a pull request. A passing run does not replace the required checks.

`scripts/check_local_coverage.py` fails when a local run leaves a job out without a
word (CI-008). It reads the log of the run, and takes the other jobs by name:

```sh
sh scripts/run-ops-local.sh .github/workflows/ci.yml > local.log
python3 check_local_coverage.py .github/workflows/ci.yml --log local.log \
  --ran unit-tests --skipped "emulator: needs a device"
```

## Refs that a reusable accepts (CI-034)

A job of a reusable that checks out scripts at `scripts_ref` stops before the
checkout unless the value is a full commit SHA or a release tag such as `v6.32.0`. A
branch name fails, because a branch can move under a job that holds a token. An empty
value works in this repository only. `check_workflow_jobs` of `ops-repo-ci` fails when
a reusable of the caller has such a checkout and no test before it.

## Artifact and SARIF names

With `concurrency_suffix`, each artifact and SARIF category of
`common-secrets-sast`, `common-supply-chain`, and `common-scorecard` ends in
`-<suffix>`, so two calls in one run do not collide. An empty suffix keeps the
names without one. The suffix can be a path: in an artifact name, each character
other than a letter, a digit, `.`, `_`, and `-` becomes `-`. `check_workflow_jobs`
fails when a reusable has the input and does not use it in such a name, or when
an artifact name has the raw suffix.

## Call every reusable workflow from a second repository

`scripts/caller_harness.py` keeps one passing and one failing call for each
reusable workflow in `fixtures/harness/cases.yml`. `local` runs the calls on
this machine, and `push` runs them on GitHub from a temporary branch of a second
repository. Run `push` before a tag. A reusable workflow without a case, or
without a reason, stops the harness.

Another ops repository keeps its own `fixtures/harness/cases.yml` and runs the
harness of its commondevops pin:

```sh
python scripts/caller_harness.py push --source <owner>/<repo> --root <its checkout> --repository <owner>/<second repo>
```

`copy` in the case file maps a folder of the caller to a folder of the tested
repository, for fixtures with a lockfile. `files` is written over it, `changes` is
the second commit, and `github_only` lists the calls that `local` skips.

A workflow whose modes run different steps has `modes` instead of one pair: a
mapping from a mode name to its own `pass`, `fail`, `why`, and `github_only`. The
calls are named `<workflow>-<mode>-pass` and `<workflow>-<mode>-fail`, and a mode
without both calls and without `why` stops the harness (CMN-HARNESSMODE-001).
`needs` in a pair names a call that ends before its passing call starts.

`actor` in a pair runs its calls as that actor, such as `dependabot[bot]`, who
is also the author of the pull request. `open_issues` gives each call, `pass`
and `fail`, the titles that a stand-in `gh` lists as open issues. `local` runs
these calls in one runner per actor and list. `push` leaves them out, because
GitHub cannot fake either.

## Local parity via `scripts_ref` (CMN-WF-004)

Consumers should not copy `check-ci-docker.sh`. Pin this repo, sparse-checkout
`scripts/`, and wrap with env prefixes:

```sh
# After checking out pirlruc/commondevops@<sha> into _commondevops/scripts
COMMONDEVOPS_CI_IMAGE="${MY_CI_IMAGE:-ghcr.io/pirlruc/ci-lint:6.36.0@sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4}"
COMMONDEVOPS_DOCKER_STEPS="actionlint shellcheck hadolint zizmor yamllint"
export COMMONDEVOPS_CI_IMAGE COMMONDEVOPS_DOCKER_STEPS
sh _commondevops/scripts/check-ci-docker.sh
```

`check-ci-docker.sh` sources `ci-steps.sh` (POSIX `sh`, Alpine has no bash).
Host-available tools stay on PATH via `check-ci-local.sh`; missing tools run
in the digest-pinned image. Per-repo wrappers should only set the env prefix
and optional local image tag.

`scripts_ref` on reusable workflows must equal the caller `uses:` pin (CI-034).
The same SHA is the sparse-checkout ref for this runner.

---

## Published-image rescan caller (CMN-RESCAN-001)

Copy-ready job. Pin containerdevops **6.28.0**
(`46242787982d0d0ada255945672c7884c1480dfc`) for both `uses:` and `scripts_ref`.
Digest-pin the image (CI-026); do not float on `:latest`.

```yaml
  published-rescan:
    if: github.event.pull_request.user.login != 'dependabot[bot]'
    permissions:
      contents: read
      actions: read
      security-events: write
      packages: read
    uses: pirlruc/containerdevops/.github/workflows/container-published-rescan.yml@46242787982d0d0ada255945672c7884c1480dfc # 6.28.0
    with:
      image: ghcr.io/pirlruc/<image>@sha256:<digest>
      scripts_ref: 46242787982d0d0ada255945672c7884c1480dfc # 6.28.0
      pkg_types: library
      ignorefile: docker/<image>/.trivyignore.yaml
      results_artifact: published-<image>-scan
      sarif_category: trivy-image-<image>
      blocking: true
    secrets:
      scripts_token: ${{ secrets.CONTAINERDEVOPS_READ_TOKEN }}
```

Model: [cppdevops-security.yml](https://github.com/pirlruc/cppdevops/blob/main/.github/workflows/cppdevops-security.yml)
published-ci-cpp-rescan job. Probe skips the scan when GHCR is not pullable.

## Public callers and jobs that are not language gates

This repository is public today and is going private again. A public workflow
cannot `uses:` a private reusable workflow. `checkout_token` is read only after
the workflow file loads, so it does not fix that. While this host is private,
public callers keep their own jobs. Tag 5.1.2 is
[the tree](https://github.com/pirlruc/commondevops/tree/5.1.2), not a GitHub
Release.

These jobs do not replace a Kotlin or Android gate:

- `common-secrets-sast` runs semgrep `--config` from `semgrep_config` (default
  `auto`). That is not `p/kotlin` (KT-SEC-002). Pass `semgrep_config: p/kotlin`.
- `common-supply-chain` Syft-on-directory does not see a Gradle graph, so it is
  not the Android CycloneDX grype gate (KT-SEC-004).
- `common-release` and `artifact-sweep` are for image publishers. `artifact-sweep.yml` is also `workflow_call`, so another repository can run the same sweep.
- `schedule-liveness.yml` is not reusable. It checks the schedules of this repository each day and keeps one tracking issue open while one is silent (CI-072).

`common-doc-verify` looks in `scripts/` and then `.github/scaffold/scripts/`
for the YAML and link checkers, and fails closed when neither copy exists.
`common-scaffold-verify` does the same for `issues-sync.py` and
`setup-library-submodules.sh`.

`common-infra-lint` passes `--severity` from `shellcheck_failure_threshold` and
`--failure-threshold` from `hadolint_failure_threshold`. A missing key fails
closed. `run_shfmt: true` runs `shfmt --diff` (off by default on infra lint).
`common-doc-verify` runs `shfmt` and `markdownlint-cli2` unless the caller
turns them off, and runs `lychee` when that input is true. `common-ansible-verify` runs yamllint, ansible-lint, the caller's
guardrail script, and Molecule. `playbooks` syntax-checks each named
playbook. `public_submodules` inits those paths before the lint. Its
`scripts_ref` input is deprecated and ignored, with a warning (CI-070), because
the workflow checks out no commondevops script. `results_retention_days` on
`common-supply-chain` defaults to 1. `common-secrets-sast` uploads redacted
gitleaks and semgrep JSON when `upload_results` is true, kept for
`results_retention_days` (default 1, CI-041).

## Check permissions and runners

`common-doc-verify`, `common-infra-lint`, `common-secrets-sast`,
`common-pins-verify`, `common-scaffold-verify`, `common-token-audit`,
`common-ansible-verify`, `common-tofu-verify`, `common-sops-verify`,
`common-threshold-drift`, `common-buf`, `common-swift`, and
`common-dependency-review` request no write scope (CMN-PERM-001).
`common-infra-lint` and `common-secrets-sast` also request `packages: read`
so the job can pull `ci-lint`. `common-supply-chain` and `common-scorecard`
request `security-events: write` because they upload SARIF. Publish stays on
`common-release.yml`, `common-release-sign.yml`, `common-release-digests.yml`,
and the image workflows.

Every reusable workflow with a Linux job accepts `runs_on` (CMN-RUN-001), a
JSON value for `runs-on`. The default is the hosted `ubuntu-24.04` label.
`ops-repo-ci.yml` and `devops-security-orchestrator.yml` pass it on to the
workflows of this repository that they call, not to the containerdevops rescans
of the orchestrator. macOS jobs keep their own label.

`common-token-audit` takes `scorecard_token`, `guardrails_token`,
`containerdevops_token`, `checkout_token`, `packages_token` (a token that only
reads packages) and `release_token`, all optional, and names each with its end
date.

## `common-tofu-verify.yml`

Runs `scripts/check-tofu.sh` inside the caller-supplied `ci-iac` image:
`tofu fmt -check -recursive`, `tflint --recursive`, and `tofu init
-backend=false` plus `tofu validate` in every directory that commits a
`.terraform.lock.hcl`. `test_directory` and newline-separated `test_directories`
also run `tofu test` there; the step fails when they name no directory.
`concurrency_suffix` distinguishes parallel calls. The
job does not plan or apply. Pass `image` as a digest. `container_username`
and `container_token` log in to GHCR; empty values use `github.actor` and
`github.token`. `blocking` defaults to true. A repository with no `.tf`
files succeeds.

## `common-sops-verify.yml`

Runs `scripts/check-sops-ciphertext.sh`. A `*.sops.*` file must contain
SOPS metadata (`sops:` YAML, `"sops":` JSON, `[sops]` INI, or `sops_` dotenv)
and `ENC[AES256_GCM` ciphertext, and must not contain a
private key block. Every value outside `sops:` must be `ENC[AES256_GCM,…]`.
Empty and null values pass, and so does a value that the metadata of the file
leaves in plain text (`unencrypted_suffix`, by default `_unencrypted`,
`unencrypted_regex`, `encrypted_suffix` or `encrypted_regex`). YAML files
need PyYAML, which the hosted image and `ci-iac` have. `.sops.yaml` must name a real Age recipient. Paths under
`vendor/`, `docs/guardrails/`, and `.github/scaffold/` are skipped.
`host_mode: true` runs the script on the runner and does not pull an image.
Otherwise the job uses the `ci-iac` image. `container_username` and
`container_token` log in to GHCR. The workflow requests no Age private key
and does not decrypt. `blocking` defaults to true. `require_files: true` fails
when no `*.sops.*` files exist; otherwise a repository with no SOPS files
succeeds. `concurrency_suffix` distinguishes parallel calls.

## `common-dependency-review.yml`

Runs `actions/dependency-review-action` on a pull request. `fail_on_severity`
defaults to `high`. `deny_licenses` and `allow_licenses` are optional SPDX
lists, and only one of them can be set. The job is skipped when the caller
event is not a pull request.

The action does not get `deny_licenses`, because it reads `X-or-later` as a
match of a denied `X-only`. `scripts/dependency_licenses.py` reads the same
comparison of the dependency graph and matches as `license_gate.py` does: each
form is denied by its own name, and a bare `GPL-2.0` covers both. Of
`A OR B` one side without a hit is enough, and `A AND B` needs both. A licence
that is no SPDX expression fails. A `deny_licenses` entry that is no SPDX id
fails too, against `scripts/spdx-license-ids.txt`, the list of the pinned
action; the deprecated names, `id+` and `LicenseRef-` pass, a family such as
`GPL` or `CC-BY-NC` does not. A package without a licence is named and
passes. No input leaves a package out.

The three files come from the commit of this workflow through the contents
API, not from a second checkout: CodeQL reads a checkout with a `ref` in a
pull request job as the head of the pull request
(`actions/untrusted-checkout/medium`). The caller token must read this
repository, as it must for a checkout.

## `common-buf.yml`

Runs `buf lint`, then `buf breaking` against the pull-request base ref, or
against the previous commit SHA on a push (`.git#ref=`, not `branch=`).
The image is `bufbuild/buf` 1.61.0 by digest.
A `working_directory` that does not exist fails. A tree with no `.proto` files
fails too, unless the caller passes `allow_missing: true` (CI-035).
The first commit skips breaking. `blocking` defaults to true.
`working_directory` can be a subdirectory. buf runs at the repository root,
because `.git` is there, and compares that directory only.
Cross-repo callers pass `scripts_ref` equal to the `uses:` pin. The runner
needs Docker, which `ubuntu-24.04` provides.

## `common-swift.yml`

Runs `swift test` in digest-pinned `swift:6.1` on `ubuntu-24.04`.
`macos: true` adds a `macos-15` job. The default is false.
A `working_directory` that does not exist fails. A tree with no
`Package.swift` fails too, unless the caller passes `allow_missing: true`
(CI-035). `blocking` defaults to true.
Cross-repo callers pass `scripts_ref` equal to the `uses:` pin.
An Xcode project uses `common-ios-xcode.yml` instead.

## `common-ios-xcode.yml`

Opt-in `macos-15` job. It runs `xcodebuild` for an `.xcodeproj`, an
`.xcworkspace`, or a Swift package. `run_swiftlint`, `run_swiftformat`,
and `run_maestro` default to false. Those tools are checksum-pinned
release archives. A caller that does not set them does not download them.
The job fails when there is nothing to build, and when `run_maestro` is true
and the flows directory is missing (CI-035).
The download helper comes from the `scripts_ref` checkout of this repository.

## `common-tla-verify.yml`

Runs TLC on each `specs/*.tla` that has a sibling `.cfg`. The jar is
tla2tools 1.7.4 and the JRE image is digest-pinned. A `specs_dir` that does
not exist or has no model fails (CI-035). A caller that has no model yet
passes `allow_missing: true`. The script comes from the `scripts_ref`
checkout, so the caller does not vendor it.

## `common-openapi-diff.yml`

Compares an OpenAPI document with the same path at the pull request base
using oasdiff 1.42.0. A breaking change fails, unless the major version of
`info.version` is higher than in the base document (APP-HTTP-004): the job then
passes and lists the changes in the job summary. A missing or unreadable version
does not allow a break. With `blocking: false` the check is green and the summary
holds the findings; an error of the tool still fails. A `spec` that does not exist
fails (CI-035) unless the caller passes `allow_missing: true`. A document that
is new in the pull request passes. A `base_ref` that does not resolve fails.
A push compares with the commit before the push. A run that has no base, such
as the first commit, passes with a notice that nothing was compared. The script
comes from the `scripts_ref`
checkout, so a caller can delete its copy of `openapi-diff.sh`.

## `common-scope-audit.yml`

Reads task ids from the pull request title and body and lists changed
paths that `docs/issues.yml` does not name. The findings do not fail the job.
The script comes from the `scripts_ref` checkout.

## `common-required-jobs.yml`

The caller job sets `if: always()`, lists every blocking job in `needs`,
and passes `results: ${{ toJSON(needs) }}`. The reusable fails when any
result is not `success` or `skipped`, and when every result is `skipped`,
because then nothing ran (CI-073). `allow_all_skipped: true` accepts that
case. It does not set `if: always()` itself. `runs_on` defaults to
`ubuntu-24.04`. No checkout and no token.

## `common-suppression-diff.yml`

Checks out the caller with full history and runs `check_suppressions.py`.

Set `pinned_script: true` to run the checker of `scripts_ref`. The caller then
vendors nothing, and a pull request cannot change the script that judges it.
The default is `false`, which runs the copy in the caller:

```yaml
  suppressions:
    permissions:
      contents: read
    uses: pirlruc/commondevops/.github/workflows/common-suppression-diff.yml@<sha>
    with:
      pinned_script: true
      scripts_ref: <sha>
```

Without `pinned_script`, callers vendor `scripts/check_suppressions.py`
and every `scripts/suppression_*.py` module it imports:

- `scripts/check_suppressions.py`
- `scripts/suppression_diff.py`
- `scripts/suppression_gates.py`
- `scripts/suppression_markers.py`
- `scripts/suppression_parse.py`
- `scripts/suppression_patterns.py`
- `scripts/suppression_rules.py`

A preflight check verifies that every `suppression_*.py` module imported by
`scripts/check_suppressions.py` exists in the caller repository before running
the checker; callers that still vendor the legacy self-contained single-file
`scripts/check_suppressions.py` continue to work.

An added suppression marker is allowed
only when the line cites `deviation: <ID>` and that entry has `epic`.
Added lines in `.trivyignore`, `.trivyignore.yaml`, `.grype.yaml`,
`.hadolint.yaml`, `.semgrepignore`, and `.gitleaksignore` are the same kind of
suppression. The last two formats have no trailing comment, so the citation
is on the comment line directly above the entry. The deviation has `epic`,
`approved_by`, and a `review` date inside `lint_exception_max_days`.
Lowering a gate in `profile.thresholds.yml` fails the job: a weaker number,
a flag switched off, a higher severity, or a shorter deny list. A removed key
fails unless an approved deviation names it in `key`. A new or changed
deviation without `epic` and `approved_by` fails, and so does one that changes
`repo_value` and keeps its `review` date. A test file that drops
assertions prints an advisory and does not fail. The checker exempts
`scripts/check_suppressions.py` and `scripts/test_check_suppressions.py`
by exact path. A caller passes `--exempt` for a fixture file. A file
with the same basename elsewhere is scanned. A deleted test file prints
an advisory with its assertion count. `blocking: false` makes
the finding advisory. Cross-repo callers pass `scripts_ref` equal to the
`uses:` pin. The scripts stay in the caller.

## `common-pins-verify.yml`

Checks out the caller and runs `scripts/check-submodule-pins.sh`. The
expected gitlinks stay in that caller script. Cross-repo callers pass
`scripts_ref` equal to the `uses:` pin. The script is not checked out from
this repository.

## `common-threshold-drift.yml`

Checks out the caller, then checks out `pirlruc/guardrails` at the
`docs/guardrails` gitlink, and compares every key of every
`scripts/<pack>.profile.thresholds.yml` with that pack. Lists are compared
too. A key the pack does not have fails unless `extra_keys` names it, and a
run that compared nothing fails (CI-035).

| Input | Default | Notes |
|-------|---------|-------|
| `extra_keys` | `""` | Space-separated keys that only the caller has |
| `vendored_dir` | `scripts` | Directory of the vendored profiles |
| `drift_script` | `""` | A caller script to run in place of the comparison |

A caller that has `scripts/check-threshold-drift.sh` and passes neither
`extra_keys` nor `drift_script` keeps running that script.
`checkout_token` is required, because that submodule is private
(`GUARDRAILS_READ_TOKEN`). Dependabot pull requests skip this job because
they cannot read Actions secrets.

## `common-policy.yml`

Checks that read the caller repository and build nothing, in one job. The five
parts are on by default, and a call with every part off fails (CI-035). The
scripts come from the commit of the called workflow, so there is no
`scripts_ref`. An ops repository gets the same checks from `ops-repo-ci.yml`.

| Input | Default | Notes |
|-------|---------|-------|
| `run_ignore_horizon` | `true` | Fail when a scanner ignore is past `vuln_ignore_max_days` (DOCKER-SEC-001). Reads the threshold from the `docs/guardrails` submodule with `guardrails_token` |
| `run_workflow_policy` | `true` | Fail on a concurrency group or a top-level permission that breaks the policy (CI-025, CI-058) |
| `run_workflow_jobs` | `true` | Fail on a job skipped through its `needs`, a branch as the ref of a privileged job, or a shared result name (CI-034, CI-058, CI-071) |
| `run_schedule_liveness` | `true` | Warn when a schedule has not run for two periods plus 24 hours (CI-072) |
| `run_tag_format` | `true` | Fail when an `on.push.tags` filter, read as GitHub reads it, does not select the newest release tag, also selects the other tag shape, or is a regular expression (REL-VER-004). The shape comes from `release-please-config.json`, else from the newest tag |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

```yaml
  policy:
    permissions:
      contents: read
      actions: read
    uses: pirlruc/commondevops/.github/workflows/common-policy.yml@<sha>
    secrets:
      guardrails_token: ${{ secrets.GUARDRAILS_READ_TOKEN }}
```

This replaces a job with one checkout for the caller, one for the scripts, and
one for the guardrails submodule, and a wrapper script for the schedules. A
repository without the submodule sets `run_ignore_horizon: false`. The job does
not run on Dependabot pull requests.

## `checkout-guardrails` action

Checks out the private guardrails submodule at the commit that the caller pins
(SC-DEP-004). It needs a checkout of the caller first, and it keeps no
credentials.

```yaml
      - uses: pirlruc/commondevops/.github/actions/checkout-guardrails@<sha>
        with:
          token: ${{ secrets.GUARDRAILS_READ_TOKEN }}
```

| Input | Default | Notes |
|-------|---------|-------|
| `token` | required | An empty token fails and names the secret |
| `root` | `.` | Folder of the caller checkout |
| `path` | `docs/guardrails` | Path of the submodule |
| `repository` | `pirlruc/guardrails` | Repository of the submodule |
| `sparse_checkout` | `""` | Files to check out, one per line. Empty checks out all |
| `secret_name` | `GUARDRAILS_READ_TOKEN` | Name in the error message |

The output `sha` is the pinned commit.

## `common-deviation-reminder.yml`

Keeps one issue open for each entry of `docs/guardrail-deviations.yml` whose
`review:` date is at most `days` away. The issue names the ignore lines that cite
the deviation. Later runs update it, and it closes when the entry changes. Call
it from a schedule.

| Input | Default | Notes |
|-------|---------|-------|
| `days` | `8` | A weekly schedule needs at least 8, so no date falls between two runs |
| `dry_run` | `false` | Print the changes and write no issue |

## `common-main-health.yml`

Keeps one issue open while a workflow fails on the default branch (CI-084), so a
failed scheduled run is seen. Each workflow has its own issue, titled
`<workflow> fails on <branch>`. The next failure updates it, and a run without a
failed or cancelled job closes it. A cancelled run and any other branch change
nothing. Call it as the last job:

```yaml
  main-health:
    if: always()
    needs: [tests, docs]
    permissions:
      contents: read
      issues: write
    uses: pirlruc/commondevops/.github/workflows/common-main-health.yml@<sha> # <tag>
    with:
      results: ${{ toJSON(needs) }}
```

| Input | Default | Notes |
|-------|---------|-------|
| `results` | required | `toJSON(needs)`. A value without a job fails |
| `dry_run` | `false` | Print the changes and write no issue |

## `common-green-main.yml`

Holds a release until the default branch is green at the released commit (CI-084,
REL-PUB-001). For each workflow it takes the newest completed run on the default
branch whose commit is the released one or an ancestor of it, and that run has to
be a success. A later run, a run of a pull request and a skipped run are passed
over, and any other conclusion, also `cancelled`, fails. A workflow that is named
and has no such run fails, as does an answer that cannot be read (CI-035). A run
of the released commit that is still going is not waited for.

Put it in front of the job that tags or publishes:

```yaml
jobs:
  green-main:
    permissions:
      contents: read
      actions: read
    uses: pirlruc/commondevops/.github/workflows/common-green-main.yml@<sha> # <tag>
    with:
      workflows: ci.yml

  publish:
    needs: [green-main]
    # the job that creates the release
```

| Input | Default | Notes |
|-------|---------|-------|
| `workflows` | `""` | File names below `.github/workflows`, separated by spaces or lines. Empty means every active workflow that has a run on the default branch |

`common-version-preflight.yml` does not do this check, because the extra
`actions: read` would stop every caller that does not grant it.

## `common-scan-upload.yml`

Sends the scan reports of the run to a findings server such as DefectDojo
(`POST /api/v2/reimport-scan/`). The job asks GitHub for its identity token for the
audience `<url>/api/v2/reimport-scan/`, and a gateway in front of the server checks it,
so the caller stores no API key. Each report becomes one test, named by its path below
the artifact, in the engagement `ci` of the product. The server closes the findings
that a new report no longer has.

Only a push, a schedule, or a manual run on the default branch uploads. Any other
event, such as a pull request, ends with a notice, so a pull request cannot close
findings. An address that does not answer warns and passes; a refused report, a
report over 20 MiB, and a run without a report fail.

Only a file with one of these names is sent, and the name picks the parser:

| File | DefectDojo scan type |
|------|----------------------|
| `grype.json` | Anchore Grype |
| `trivy.sarif`, `zizmor.sarif` | SARIF |
| a name that ends in `.cdx.json` or `-cdx.json` | CycloneDX Scan |
| `gitleaks.json` | Gitleaks Scan |
| `semgrep.json` | Semgrep JSON Report |
| `pip-audit.json`, `pip_audit.json` | pip-audit Scan |
| `bandit.json` | Bandit Scan |
| `mobsf.json` | Mobsfscan Scan |
| `dockle.json` | Dockle Scan |
| `results.json` in a folder with `kics` in its name | KICS Scan |

The caller's `if:` names the result of each job it needs (CI-071): a scan job that
fails still sends its reports, and one that was skipped has none to send.

```yaml
  upload-scans:
    if: >-
      ${{ !cancelled() && needs.secrets-sast.result != 'skipped'
      && needs.supply-chain.result != 'skipped'
      && github.event_name == 'push' && vars.DEFECTDOJO_URL != '' }}
    needs: [secrets-sast, supply-chain]
    permissions:
      contents: read
      actions: read
      id-token: write
    uses: pirlruc/commondevops/.github/workflows/common-scan-upload.yml@<sha> # <tag>
    with:
      url: ${{ vars.DEFECTDOJO_URL }}
    secrets:
      cf_access_client_id: ${{ secrets.CF_ACCESS_CLIENT_ID }}
      cf_access_client_secret: ${{ secrets.CF_ACCESS_CLIENT_SECRET }}
```

| Input | Default | Notes |
|-------|---------|-------|
| `url` | required | https base address, no path, query or trailing slash |
| `pattern` | `common-*-results*` | One glob for `actions/download-artifact`. The default takes the results of `common-secrets-sast` and `common-supply-chain` |
| `run_id` | `""` | Empty means this run. A manual run names an earlier run of the default branch to send its reports again |
| `product` | `""` | Empty means `owner/repository` |
| `product_type` | `Research and Development` | Type of a product that the upload creates |

Secrets `cf_access_client_id` and `cf_access_client_secret` are optional, and go
together. A manual run (`workflow_dispatch`) reads them from the repository
secrets `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET`. The script reads every header from its environment and hands it to curl
on standard input, so no token is in an argument or in the log.

## `common-guardrails-report.yml`

Reports `docs/guardrail-deviations.yml` of the caller to Forseti with
`NjordLabs/forseti-report-action`, pinned by commit (REL-PUB-007). The job proves
itself with its GitHub identity token, so the caller stores no API key. It replaces
a copied `guardrails-report.yml`, and a new release of the action changes this file only.

Only a run on a tag sends a report, so a branch push sends nothing. The caller holds
the tag glob: use the glob of its release tags, so every release tag is reported.
An address that does not answer (no connection, or HTTP 502, 503, 504 or 52x) warns
and passes. A refused report fails the job, as does a job without `id-token: write`.

```yaml
on:
  push:
    tags:
      - "v[0-9]*.[0-9]*.[0-9]*"

permissions: {}

jobs:
  report:
    permissions:
      contents: read
      id-token: write
    uses: pirlruc/commondevops/.github/workflows/common-guardrails-report.yml@<sha> # <tag>
    with:
      forseti_url: ${{ vars.FORSETI_URL }}
    secrets:
      cf_access_client_id: ${{ secrets.CF_ACCESS_CLIENT_ID }}
      cf_access_client_secret: ${{ secrets.CF_ACCESS_CLIENT_SECRET }}
```

| Input | Default | Notes |
|-------|---------|-------|
| `forseti_url` | `""` | https address of Forseti. Empty sends nothing, with a notice |

Secrets `cf_access_client_id` and `cf_access_client_secret` are optional, and go
together. A manual run reads them from the repository secrets `CF_ACCESS_CLIENT_ID`
and `CF_ACCESS_CLIENT_SECRET`.

## `common-eol-watch.yml`

Keeps one issue open for each version in use that is at most `warn_days` before its
end of life, or past it. The dates come from [endoflife.date](https://endoflife.date).
Later runs update the issue, and it closes when the version is not in the file any
more. Call it from a schedule, once per product.

Let `versions_file` be the file that sets the version, so the watch cannot fall
behind it:

```yaml
    with:
      product: debian
      versions_file: docker/app/Dockerfile
      versions_pattern: '^FROM debian:([0-9.]+)'
```

A version that the service does not know, a failed request, and a file without a
version fail the job, and no issue changes then (CI-035). `22.11.0` counts as `22` when
the service lists only that.

| Input | Default | Notes |
|-------|---------|-------|
| `product` | required | Name at endoflife.date, such as `python`, `nodejs`, `debian`, or `alpine-linux` |
| `versions_file` | required | Without a pattern: one version per line, and `#` starts a comment |
| `versions_pattern` | `""` | Regular expression with one group, which is the version |
| `warn_days` | `90` | Days before the end of life that open an issue |
| `dry_run` | `false` | Print the changes and write no issue |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-fleet-liveness.yml`

Checks from outside a list of repositories that their events still start runs
(CI-072). It fails for a repository with commits in the window but no workflow
run, and for a pull request merged in the window whose head commit has no check
suite. An API error, an empty list, or an empty token fails the job (CI-035).
Call it from a schedule in another repository than the ones it checks.

| Input | Default | Notes |
|-------|---------|-------|
| `repositories` | required | `owner/name`, one per line or separated by spaces |
| `days` | `8` | A weekly schedule needs at least 8, so no day falls between two runs |

The secret `fleet_token` reads the commits, pull requests, Actions runs and check
suites of every repository. A fine-grained token with read access to Actions,
Checks, Contents and Pull requests on those repositories is enough. This repository runs it weekly from `devops-security.yml`, and skips it
with a warning while `FLEET_LIVENESS_TOKEN` is not set.

## `common-image-guard.yml`

Fails a Dependabot pull request that changes an image path. Dependabot gets no
secrets, so the image build skips such a pull request and the required job would
pass without a build or a scan. A maintainer takes the commits into a `feature-*`
branch, where the image builds. On any other event or author the job is skipped.
List the job in the needs of the required job.

| Input | Default | Notes |
|-------|---------|-------|
| `image_paths` | required | Paths or `fnmatch` patterns, one per line. A path ending in `/` matches the folder |
| `concurrency_suffix` | `""` | Separates two calls in one workflow |

## `common-version-preflight.yml`

On a pull request, the version sources have to agree. On a tag they have to match
the tag, and no GitHub Release may exist for it (REL-VER-003, REL-PUB-001). Make
it the first job of a release workflow, and let the other jobs need it.

| Input | Default | Notes |
|-------|---------|-------|
| `sources` | required | One source per line: `file#key.path` for JSON or TOML, or `file\|pattern` with one group. The first match counts |
| `tag` | tag of the event | Without a tag, the sources are compared with each other and at least two are needed |
| `allow_existing_release` | `false` | Accept an existing release. An event of type `release` always accepts it. A draft is not visible to this job |

```yaml
    with:
      sources: |
        pyproject.toml#project.version
        CHANGELOG.md|^## \[(\d+\.\d+\.\d+)\]
```

## `common-release-rehearsal.yml`

Runs the build side of a release on a pull request with read permission, and
publishes nothing. It selects the files with the script of `common-release.yml`
and `common-release-sign.yml`, writes the checksums, and signs with a key that it
makes and drops, so the public transparency log gets no entry.

It takes `static_files`, `generate_sbom`, `attach_sbom`, `sbom_artifact`,
`release_artifact`, `release_files`, and `runs_on` as `common-release-sign.yml`
does. `concurrency_suffix` separates two calls in one workflow, and is part of the
artifact name. `tag` is the planned tag: it fails on a wrong form or an existing tag. The
files and the summary are kept for one day as the artifact `release-rehearsal`.
The summary names what only a real release can do: the keyless signature, the
provenance attestation, the generated notes, and the release itself.

## `common-release-verify.yml`

Downloads a published release and checks it as a consumer would. It also has a
`workflow_dispatch` trigger, and it accepts an older tag.

| Input | Default | Notes |
|-------|---------|-------|
| `tag` | required | The release to verify |
| `assets` | `""` | Expected assets as file names or globs, separated by white space. Each one needs a `.sha256` asset that matches |
| `require_signature` | `true` | Each asset needs a `.sigstore.json` bundle from `signer_workflow` for this repository (SC-SIGN-001) |
| `require_attestation` | `true` | Each asset needs build provenance (SC-PROV-001). Set `false` in a private repository |
| `signer_workflow` | `common-release-sign.yml` | `owner/repo/.github/workflows/file` of the signer |
| `check_images` | `false` | Each digest in the release notes has to resolve, and each tag has to point to its digest |
| `image_identity` | `""` | Certificate identity regexp of the images. Empty does not verify image signatures |

A call without `assets` and without `check_images` fails.

## `common-client-contract.yml`

Checks a repository that calls an HTTP API. With `lock`, the vendored contract
files have to match the locked release, and the lock has to be the newest release.
With `generator_command`, the job deletes the tracked files of `client_path`,
generates the client again, and fails when git sees a difference.

The secret `contract_token` reads the release of the service. A run with `lock` and
without it fails and names it. The lock script comes from this repository, at the
commit of the workflow, so the token needs no access to the scaffold. The generation
needs no secret, except for a private `generator_image`: see
[Private images](#private-images-in-a-caller-stack).

A Dependabot pull request has no Actions secrets. Without `contract_token`, the
job only compares the files with the lock and leaves out the release comparison
and the newest-release check. Without `container_token`, it leaves out the
generation when `generator_image` cannot be pulled. The job summary says so.

| Input | Default | Notes |
|-------|---------|-------|
| `lock` | `""` | Path of the contract lock. Empty skips the lock checks. |
| `fail_on_outdated` | `true` | Fail when the service has a newer release than the lock. With false the job only warns. |
| `generator_command` | `""` | Command that writes the client. Empty skips the generation. |
| `client_path` | `""` | Folder that the generator writes. It has to be tracked by git. |
| `generator_image` | `""` | Image with a digest that has the generator. Empty runs the command on the runner. |
| `clean` | `true` | Delete the tracked files of client_path before the generation, so a generator that writes nothing fails. Set false when hand-written files are in the folder. |
| `container_registry` | `ghcr.io` | Registry for the optional login |
| `container_username` | `""` | User for the registry login. Empty uses `github.actor`. |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-tenant-outsider.yml`

Starts the test stack of the caller and reads the routes from its OpenAPI
document, so a new route cannot be missed. Each route has to answer an outsider
with 403 or 404. First, each GET has to answer the member with 2xx: a wrong URL
or a made-up identifier would otherwise look like a refusal. 401 fails, because
the outsider has to be a signed-in user.

The member calls no other method, because it would change the data. So a GET that
answers the member has to have the same identifiers for each POST, PUT, PATCH,
and DELETE: `DELETE /notes/{id}` needs `GET /notes/{id}` or a GET below it. An
open GET counts too. Without one, name the route in `unproven_routes`. A path item
that is a `$ref` fails, because its routes are not in the document. Bundle it first.

The seed file has `outsider` and `member` with their request headers, `params`
with one value for each path parameter, and optional `routes` with a `body`,
`query`, or `params` for one route. A parameter without a value fails the job.
The stack has to run on the runner, because the outsider also calls `DELETE`.

Version 2 of the seed file names any number of identities (APP-TENANT-002):

```json
{"version": 2, "owner": "anna",
 "params": {"tenantId": "1", "noteId": "7"},
 "identities": {
   "anna": {"headers": {"Authorization": "Bearer a"}},
   "berta": {"headers": {"Authorization": "Bearer b"}},
   "carl": {"headers": {"Authorization": "Bearer c"}, "params": {"tenantId": "2"}},
   "dora": {"headers": {"Authorization": "Bearer d"}, "denied": ["DELETE /tenants/{tenantId}/notes/{noteId}"]}}}
```

- The `owner` takes the place of the member, and the top `params` are its identifiers.
- `berta` is an outsider for every route.
- `carl` has his own tenant. His `params` replace those of the owner, so he sends note 7
  of anna below tenant 2. Routes that have only his identifiers are not judged, and a
  GET there has to answer him: else tenant 2 could be made up.
- `dora` is a lower role. She has to be refused on the `denied` routes only, and at
  least one other GET has to answer her: else she may not be signed in at all.

An unknown key fails. A file without `version` works as before.

| Input | Default | Notes |
|-------|---------|-------|
| `spec` | required | Path of the OpenAPI document. The start command may write it. |
| `start_command` | required | Command that starts the stack, waits until it is ready, and writes the seed file |
| `base_url` | required | URL of the stack on this runner, such as `http://127.0.0.1:8080` |
| `seeds` | required | Path of the JSON seed file with the headers of the outsider and of the member, and the identifiers for the path parameters |
| `open_routes` | `""` | Routes that an outsider may read, one 'METHOD /path: reason' per line. A route without a tenant belongs here too. |
| `unproven_routes` | `""` | Routes other than a GET whose identifiers no GET can prove to the member, one 'METHOD /path: reason' per line. |
| `timeout_minutes` | `20` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-hermetic-tests.yml`

Copies the checkout into a container, runs `setup_command` online, disconnects the
network, and runs `test_command`. Then it runs the command again with a clock
moved by `shift_days`. The message says which of the two runs failed.

The moved clock needs libfaketime in the image or from the setup (`faketime` on
Debian, `libfaketime` on Alpine). A program that does not use the C library, such
as a static binary, keeps the real clock. `clock_probe` shows that: pass a command
that prints the time from the runtime under test, such as
`python -c 'import time; print(int(time.time()))'`. The job fails when it did not
move.

| Input | Default | Notes |
|-------|---------|-------|
| `image` | required | Image with a digest that runs the tests |
| `test_command` | required | Command that runs the tests. It has to work without a network. |
| `setup_command` | `""` | Command that runs online first, in the same container. It installs the dependencies, and libfaketime when the image does not have it. |
| `clock_probe` | `date +%s` | Command that prints the seconds since 1970 as the program under test sees them. The job fails when that clock does not move. |
| `shift_days` | `400` | Days that the second run moves the clock. 0 skips the second run. |
| `container_registry` | `ghcr.io` | Registry for the optional login |
| `container_username` | `""` | User for the registry login. Empty uses `github.actor`. |
| `timeout_minutes` | `30` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

### Private images in a caller stack

`common-client-contract` and `common-hermetic-tests` log in to `container_registry`
when the caller passes the secret `container_token`, a token with `read:packages`,
and log out at the end. They request `contents: read` only, so a job token cannot
pull a private image there: a new scope would stop every caller that does not grant
it (CI-031). `common-secret-leak` has `packages: read` and takes the job token too.

## `common-secret-leak.yml`

Runs an end-to-end test that enters unique made-up values, and searches
everything that the server kept. It knows the plain value, hexadecimal, base64
in each position, and gzip files. It finds no other encoding, so a pass is not
proof for a value that is encrypted, split, or compressed in another way.

An empty source fails, and each source prints the number of bytes. A match names
the file and the marker, and not the text around it. A self-test plants each form
before the search.

| Input | Default | Notes |
|-------|---------|-------|
| `test_command` | required | Command that starts the stack, enters the marked values, and writes the marker file, the database dump, and the mail. The containers stay. |
| `markers` | required | File with one name=value per line. Each value is unique, made up, and has 8 characters or more. |
| `sources` | required | Files and folders to search, one per line. An empty one fails. |
| `container_logs` | `true` | Also search the logs of the containers that `test_command` started. Containers that existed before it are not read. No container fails. |
| `timeout_minutes` | `30` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |
| `container_registry` | `ghcr.io` | Registry for the optional login |
| `container_username` | `""` | User for the registry login. Empty uses `github.actor`. |

The login is off by default. `container_login: true` logs in with `github.token`,
and the secret `container_token` (a token with `read:packages`) logs in with that
instead; either one is enough. The job runs `docker login --password-stdin` before
`test_command` and `docker logout` at the end, also after a failure. With neither,
the log says `no container_token and container_login is false; the stack can pull
public images only`. The token is not written on a command line or in the log.

The job requests `contents: read` and `packages: read`, and a token passed in is
limited to the permissions of the reusable job. The calling job must therefore
grant `packages: read`; without it the run fails with `startup_failure` (CI-031).
The package also has to grant the caller repository Actions read access.

## `common-migration.yml`

Checks out the newest tag before this commit, upgrades and seeds the database
there, and upgrades it with the current tree. The number of rows of each table has
to stay the same, except in `changed_tables`. Then the new migrations run down and
up, and the revision has to match each time. Without a tag the database starts
empty, and the log says so.

The commands run with bash in the tree whose migrations they apply. `CURRENT_TREE`
has the path of the current tree, and `TARGET_REVISION` has the revision for the
downgrade.

| Input | Default | Notes |
|-------|---------|-------|
| `setup_command` | `""` | Command that starts the database and installs the migration tool |
| `upgrade_command` | required | Applies the migrations of the current folder to the newest revision. |
| `downgrade_command` | required | Goes back to TARGET_REVISION. An empty value means an empty database. |
| `seed_command` | required | Writes rows. It runs in the tree of the last release, and CURRENT_TREE has the path of the current one. |
| `counts_command` | required | Prints a JSON object with the number of rows of each table. |
| `revision_command` | required | Prints the revision of the database, or nothing when it is empty. |
| `changed_tables` | `""` | Space-separated tables that a new migration changes on purpose |
| `timeout_minutes` | `20` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-restore-check.yml`

Proves that a backup restores (INFRA-DR-005, INFRA-DR-008). It compares the stores that
the backup and the restore name with a manifest, backs up a stack with rows, restores
it into an empty stack, and compares the rows of each table.

```json
{"stores": {"database": "database.sql", "uploads": "uploads"}}
```

Each path is below `BACKUP_DIR`, which every command gets. A store without a file, a
file without a store, a store without a row, and rows in the empty stack before the
restore fail. `STACK` is `source` or `scratch`, for commands that serve both.

`DR_PASSWORD` and the file `DR_PASSWORD_FILE` (mode 600) have a password for this run.
Use it for the test databases. The job fails when a process has it in its arguments
(INFRA-DR-009). It reads the process list 50 times a second, so a very short process
can be missed. No secret of the caller is needed.

| Input | Default | Notes |
|-------|---------|-------|
| `stores` | required | Path of the manifest |
| `backup_list_command` | required | Prints the stores of the backup script. Read them from the script, such as `backup.sh --list` |
| `restore_list_command` | required | The same for the restore script |
| `source_command` | required | Starts the stack with rows in every store |
| `backup_command` | required | Writes to `BACKUP_DIR` |
| `scratch_command` | required | Starts an empty stack, and waits until its database is ready |
| `restore_command` | required | Restores `BACKUP_DIR` into the empty stack |
| `counts_command` | required | Prints `{"database": {"people": 2}}` for `STACK` |
| `cleanup_command` | `""` | Stops both stacks, also after a failure |
| `timeout_minutes` | `20` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-canary.yml`

Runs a command against a live service. The command writes a JSON file such as
`{"news": {"count": 12, "floor": 5}, "old": {"count": 0, "expect_empty": true}}`.
A target below its floor fails the run and is named. On a pull request or in a
merge queue the job fails, because the service is not part of the change. The
request rate is only passed to the command, which has to keep it.

| Input | Default | Notes |
|-------|---------|-------|
| `command` | required | Command that asks the live service and writes the counts file |
| `counts` | `canary.json` | JSON file with one entry per target: a count and a floor, or a count and expect_empty |
| `requests_per_minute` | `20` | Passed to the command as CANARY_REQUESTS_PER_MINUTE. The command has to keep it: this workflow cannot see its requests. |
| `timeout_minutes` | `15` | Time limit of the job |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-python-scripts-test.yml`

For a repository that has some Python helper scripts and is not a Python package.
No test at all is a failure. The tools come from the hash-locked requirements of
this repository. The secret `checkout_token` (`contents:read` on
`pirlruc/commondevops`) is optional while this repository is public.

It runs the tests, branch coverage and, if asked, ruff check. It does not run
mypy, the docstring gates, vulture, deptry, bandit, the complexity and
maintainability floors, pip-audit or a mutation score. A repository whose
scripts are held to the whole Python profile calls
[pydevops `python-scripts.yml`](https://github.com/pirlruc/pydevops/blob/3.17.0/docs/workflows.md)
instead: `mode: gates` on pull requests and `mode: scheduled` on a schedule.

| Input | Default | Notes |
|-------|---------|-------|
| `tests` | `scripts/tests` | Folder of the tests |
| `source` | `scripts` | Folder of the scripts. It is on PYTHONPATH and is what coverage counts. |
| `omit` | `""` | Comma-separated file patterns that coverage does not count. Empty leaves out the tests folder. For tests beside the scripts: `scripts/test_*.py` |
| `runner` | `unittest` | unittest or pytest |
| `min_coverage` | `95` | Lowest branch coverage in percent. 0 measures nothing. |
| `run_ruff` | `true` | Run ruff check on source and tests. The caller owns the ruff configuration. |
| `requirements` | `""` | Requirements file with hashes that the scripts need |
| `python_version` | `3.13` | Python version |
| `blocking` | `true` | Fail the job on a failed check. With false the job only warns. |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `common-config-lint.yml`

Checks configuration before a service reads it. YAML, JSON, and TOML files have to
parse, and a repeated key fails. nginx and Caddy check their own files in a
container without a network. For systemd, an unknown key fails, and a program that
is only on the server does not. Traefik has no such command, so check its files
with `files` and `schemas`. The style check of yamllint is in `common-infra-lint`.

| Input | Default | Notes |
|-------|---------|-------|
| `files` | `""` | YAML, JSON, and TOML files, one glob per line. A glob without a match fails. |
| `schemas` | `""` | JSON Schema checks, one glob=schema.json per line |
| `nginx_configs` | `""` | Main nginx files, one per line. Includes are read relative to that file. |
| `nginx_hosts` | `""` | Space-separated upstream names that only exist at run time |
| `nginx_image` | pinned nginx image | Image with a digest that has nginx |
| `caddyfiles` | `""` | Caddyfiles, one per line |
| `caddy_image` | pinned caddy image | Image with a digest that has Caddy |
| `systemd_units` | `""` | Unit files, one per line. A program that is not on the runner is not an error. |
| `blocking` | `true` | Fail the job on a failed check. With false the job only warns. |
| `concurrency_suffix` | `""` | Distinguishes parallel calls of this workflow in one run |

## `mock-api` action

A local HTTP server that drops connections and answers 429 with `Retry-After` as
planned. Use it to test a composite action or a client that has to retry. The
second call reads the requests, and fails when the client stopped before the last
response of a route, came back too early, or called a path that is not in the plan.
It prints the requests first, so the log of a failed test shows them.

```yaml
      - uses: pirlruc/commondevops/.github/actions/mock-api@<sha>
        id: mock
        with:
          mode: start
          plan: tests/mock-plan.json
      - uses: ./
        with:
          url: ${{ steps.mock.outputs.url }}
      - uses: pirlruc/commondevops/.github/actions/mock-api@<sha>
        if: always()
        with:
          mode: verify
          plan: tests/mock-plan.json
```

```json
{"routes": [{"method": "POST", "path": "/token", "responses": [
  {"drop": true},
  {"status": 429, "headers": {"Retry-After": "2"}},
  {"status": 200, "json": {"token": "made-up"}}]}]}
```

The responses of a route come in order, and the last one repeats. A response has a
`status`, and optional `headers` with `json` or `text`. The output `log` names the
file with one JSON line for each request, for assertions of your own.

## `ops-repo-ci.yml`

Single reusable entry point for language-workflow repository self-CI:
infra lint, pin verify, doc verify, secrets/SAST, Scorecard, plus opt-in
checks for published image digests, scanner ignore horizons, scheduled
workflow liveness, and workflow policy (concurrency groups and top-level
permissions).

| Input | Default | Notes |
|-------|---------|-------|
| `scripts_ref` | required | Must equal the caller `uses:` pin (CI-034) |
| `blocking` | `true` | Fail infra, docs, and secrets jobs on gate errors |
| `shell_scripts` | `scripts/*.sh` | Shell scripts for infra lint and doc verify |
| `run_shfmt` | `true` | Run shfmt from infra lint |
| `container_image` | pinned `ci-lint` Debian digest | Job container for infra lint and secrets |
| `mount_runner_git` | `true` | Bind-mount the runner git into the job container. The default image has no git, and gitleaks needs it. Set `false` for an image with its own git |
| `install_runner_packages` | `false` | Install runner packages before secrets/SAST |
| `run_scorecard` | `true` | Run OpenSSF Scorecard |
| `scorecard_blocking` | `false` | Fail the Scorecard job on findings |
| `nested_pin_repos` | `""` | Comma-separated `owner/repo` list. Reads the `uses:` and `scripts_ref` pins inside the pinned version of each repository, and fails when one is behind the newest release for more than `nested_pin_max_days` (CI-070) |
| `nested_pin_max_days` | `14` | Days that a nested pin may stay behind |
| `run_secrets` | `true` | Run secrets and SAST |
| `check_published_digests` | `false` | Fail when a pin of an image this repository published is not the newest tag or digest (CI-062). Reads `.github/workflows/*.yml` and `scripts/*.sh` |
| `check_ignore_horizon` | `false` | Fail when a scanner ignore is past `vuln_ignore_max_days` (DOCKER-SEC-001); needs `guardrails_token` |
| `check_schedule_liveness` | `false` | Warn when a scheduled workflow has not run for two periods plus 24 hours (advisory, CI-063). Requires `actions: read` on the caller job |
| `check_workflow_policy` | `false` | Fail on reusable concurrency-group (CI-058) or top-level permissions (CI-025) policy violations, and on an `upload-artifact` step without `retention-days` or above `actions_artifact_retention_days` (CI-041). A recorded CI-041 deviation with that key sets the limit. A reusable with a target input names an input in its group, and a dispatch branch compares `github.workflow` with its own name. Requires `contents: read` on the caller job |
| `check_workflow_jobs` | `false` | Fail when a job depends on a skippable job without a status function and the named results (CI-071), when an optional ref input has no `github.sha` fallback, when a job with a write scope, or one that checks out another repository at its ref input, accepts a branch there (CI-034), or when the job `required` calls `common-required-jobs` and does not need every other job of its workflow (CI-044). A job that only a schedule starts can be left out |
| `check_rescan_parity` | `false` | Fail when a `rescans` entry of the security orchestrator uses other `dockle_ignore`, `dockle_accept_files`, or `ignorefile` values than the build of the same image in this repository (a `container-image-pipeline` call, or else a `container-build` call with a literal `image_name`), or when no entry was compared. A scheduled rescan then fails only on news, such as a new advisory, and not on rules that drifted from the build (CI-047, CI-035) |
| `check_vendored_copies` | `false` | Fail when a script with a `Vendored from <repository> <tag>` header differs from its source, or names another revision than the commit that the workflows or a submodule gitlink pin of that repository (CI-034). A copy from a repository that nothing pins is listed, not compared |
| `pinned_link_lint` | `false` | Run the link linter of the pinned commondevops revision (see `common-doc-verify.yml`) |
| `run_dependabot_policy` | `false` | Check `.github/dependabot.yml` (see `common-doc-verify.yml`). The next major release defaults to `true` |
| `ruff_paths` | `""` | Paths for the doc-verify ruff check |
| `yaml_files` | `""` | YAML files for the doc-verify parser |
| `yaml_globs` | `""` | YAML globs for the doc-verify parser |

| Secret | Required | Notes |
|--------|----------|-------|
| `repo_token` | no | Scorecard token. Empty uses `github.token` |
| `guardrails_token` | no | Reads the private guardrails pin for the ignore horizon check |
| `scaffold_token` | no | Contents read on `pirlruc/github-scaffold`. The doc lint checks `.github/scaffold` out with it, so pass it only when the caller has that submodule or its vendored copies need it. `check_vendored_copies` reads the sources with it; without it the job token is used, and a source that this token cannot read fails |

## `devops-security-orchestrator.yml`

Single reusable entry point for scheduled and dispatched repository security:
`common-secrets-sast`, `common-supply-chain`, `common-scorecard`,
`common-token-audit`, optional published-image library rescans and advisory
posture rescans via containerdevops `container-published-rescan.yml`, and
`common-security-aggregate`. Both image lists default to `"[]"`, so image-less
repositories call the same orchestrator without image rescans; `rescan` and
`posture` skip when their list is `"[]"` and `aggregate` passes. An empty
string `""` fails closed (`fromJSON('')` errors).

| Input | Type | Default | Notes |
|-------|------|---------|-------|
| `rescans` | string | `"[]"` | Optional JSON array of library image scans (`image`, `pkg_types`, `ignorefile`, `results_artifact`, `sarif_category`, `blocking`, optional `verify_signature`, `run_dockle`, `dockle_ignore`, `dockle_accept_files`). `release_image` replaces `image`, see below. Empty `"[]"` skips `rescan`. |
| `posture_rescans` | string | `"[]"` | Optional JSON array of advisory `os,library` image scans (same shape; `blocking` is always `false`). `vendor_vex: true` hides the findings that the image vendor states as not affected, and lists each one. Empty `"[]"` skips `posture`. |
| `blocking` | bool | `true` | Applies to `secrets-sast`, `supply-chain`, `scorecard` (`inputs.blocking && github.event.repository.private == false`), and `rescan` (`inputs.blocking && matrix.scan.blocking`). Does not apply to `posture` or `token-audit`. |
| `scripts_ref` | string | `""` | `commondevops` SHA for script checkouts. Cross-repo callers pass the `uses:` pin (CI-034); empty uses `github.sha`. |
| `container_image` | string | `""` | Job image for `secrets-sast` and `supply-chain`. Empty uses the digest-pinned `ci-lint` and `ci-supply-chain` images. Those packages need read access, and without it the job stops with `manifest unknown`. |
| `mount_runner_git` | bool | `true` | Bind-mount the runner git into both job containers. Set `false` when the image has its own git. |
| `install_runner_packages` | bool | `false` | Install Python and curl with apt first. For a public image such as `ubuntu:24.04`. |
| `check_alerts` | bool | `false` | On a pull request, fail when a scan category has more open code-scanning alerts than the base branch (CI-069), or when an alert was dismissed after the pull request was opened and its comment cites no `deviation: <ID>` (CI-067). A rise passes when the pull request body cites an approved, in-date deviation. The caller must run the orchestrator on `pull_request`. |
| `container_scripts_ref` | string | `""` | **Deprecated and ignored.** Rescan jobs pin containerdevops directly on `uses:` and `scripts_ref:` (CI-034). Removed in the next major release. |

| Secret | Required | Notes |
|--------|----------|-------|
| `checkout_token` | no | PAT with `contents: read` on `pirlruc/commondevops` for private cross-repo callers; forwarded to `secrets-sast`, `supply-chain`, and `token-audit` for read-only script checkouts (`persist-credentials: false`). |
| `scripts_token` | no | Expiry audited. Token to read `pirlruc/containerdevops` scripts when `rescans` or `posture_rescans` is non-empty (`CONTAINERDEVOPS_READ_TOKEN`). |
| `repo_token` | no | Expiry audited. PAT with `repo` scope forwarded to `common-scorecard.yml` (`SCORECARD_TOKEN`). |
| `guardrails_token` | no | Token audited by `common-token-audit.yml` (`GUARDRAILS_READ_TOKEN`). |

Caller job `permissions:`: `contents: read`, `packages: read`, `actions: read`,
`security-events: write`, `id-token: write`. GitHub checks every job's
permissions at startup even when `rescan` and `posture` are skipped (CI-031).

Scan the newest published image without a literal digest (CI-029):

```json
[{"release_image": "ghcr.io/<owner>/<image>", "tag_suffix": "-debian", "pkg_types": "library",
  "results_artifact": "published-image", "sarif_category": "trivy-image", "blocking": true,
  "verify_signature": true}]
```

- The digest comes from the `## Image digests` section that
  `common-release-digests` writes in the release notes of the calling
  repository. The job `digests` prints it.
- The newest release that published the image counts. A release without a new
  image is skipped.
- A release that published the image and has no digest section fails, and so does
  a registry that the job cannot read.
- A scheduled build moves `latest` without a release. When `latest<tag_suffix>` is
  another image than the newest release, the scan reads `latest`.
- `results_artifact` must be unique in both lists.
- Keep a literal digest for an image that a job runs in (CI-026).

Minimal image-less caller (no image rescans):

```yaml
permissions: {}

jobs:
  security:
    permissions:
      contents: read
      packages: read
      actions: read
      security-events: write
      id-token: write
    uses: pirlruc/commondevops/.github/workflows/devops-security-orchestrator.yml@<sha>
    with:
      scripts_ref: <sha>
      blocking: ${{ github.event_name == 'workflow_dispatch' && inputs.blocking || true }}
    secrets:
      checkout_token: ${{ secrets.COMMONDEVOPS_READ_TOKEN }}
      repo_token: ${{ secrets.SCORECARD_TOKEN }}
      guardrails_token: ${{ secrets.GUARDRAILS_READ_TOKEN }}
```
