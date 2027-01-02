# commondevops

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Reusable GitHub Actions and CI images for lint, SAST, supply chain, and releases.

The images are `ci-lint`, `ci-supply-chain`, and `ci-iac`. Workflows also cover
Scorecard, OpenTofu, and SOPS.

| | |
|---|---|
| **Remote** | <https://github.com/pirlruc/commondevops> |
| **Role** | Cross-language CI infrastructure (pairs with [containerdevops](https://github.com/pirlruc/containerdevops) and [pydevops](https://github.com/pirlruc/pydevops)) |
| **Guardrails** | Pinned at `docs/guardrails/` ([pirlruc/guardrails](https://github.com/pirlruc/guardrails) tag `1.23.0`) |
| **Changelog** | [CHANGELOG.md](CHANGELOG.md) |

## Reusable workflows

Pin every `uses:` to a **commit SHA** (not `@main`). Pass the same SHA as
`scripts_ref`, and pass `checkout_token` when the caller is a different
**private** repository. Callers of `common-infra-lint`, `common-secrets-sast`,
and `common-supply-chain` also grant `packages: read`. Those jobs pull a
private `ghcr.io/pirlruc` image with `container.credentials`.

| Workflow | Purpose |
|----------|---------|
| [`common-infra-lint.yml`](.github/workflows/common-infra-lint.yml) | actionlint, shellcheck, hadolint, zizmor |
| [`common-doc-verify.yml`](.github/workflows/common-doc-verify.yml) | shellcheck, ruff, caller YAML parse, markdown link lint |
| [`common-scaffold-verify.yml`](.github/workflows/common-scaffold-verify.yml) | issues-sync `--validate-only` + `SCAFFOLD_REF` vs newest tag |
| [`common-secrets-sast.yml`](.github/workflows/common-secrets-sast.yml) | gitleaks + semgrep |
| [`common-supply-chain.yml`](.github/workflows/common-supply-chain.yml) | Syft SBOM, Grype, Trivy fs, license gate |
| [`common-scorecard.yml`](.github/workflows/common-scorecard.yml) | OpenSSF Scorecard |
| [`common-release.yml`](.github/workflows/common-release.yml) | Tag validation and GitHub Release. Optional artifact and checksums. `runs_on` selects the runner. |
| [`common-release-sign.yml`](.github/workflows/common-release-sign.yml) | The same release, plus keyless signature and provenance. Callers grant `id-token` and `attestations`. |
| [`artifact-sweep.yml`](.github/workflows/artifact-sweep.yml) | Scheduled delete of leftover `container-image*` artifacts |
| [`schedule-liveness.yml`](.github/workflows/schedule-liveness.yml) | Daily check that every schedule of this repository still starts; one tracking issue while one is silent |
| [`common-ansible-verify.yml`](.github/workflows/common-ansible-verify.yml) | yamllint, ansible-lint, the caller guardrail script, and Molecule |
| [`common-token-audit.yml`](.github/workflows/common-token-audit.yml) | Expiry check for the PATs the caller passes |
| [`common-tofu-verify.yml`](.github/workflows/common-tofu-verify.yml) | `tofu fmt`, `tofu validate`, and tflint from `ci-iac` |
| [`common-sops-verify.yml`](.github/workflows/common-sops-verify.yml) | SOPS ciphertext check from `ci-iac`. No Age private key |
| [`common-pins-verify.yml`](.github/workflows/common-pins-verify.yml) | Caller submodule gitlink assert |
| [`common-dependency-review.yml`](.github/workflows/common-dependency-review.yml) | Pull-request dependency review |
| [`common-buf.yml`](.github/workflows/common-buf.yml) | `buf lint` and `buf breaking` |
| [`common-swift.yml`](.github/workflows/common-swift.yml) | `swift test` in `swift:6.1`. macOS is opt-in |
| [`common-threshold-drift.yml`](.github/workflows/common-threshold-drift.yml) | Vendored threshold keys against the guardrails pin |
| [`common-policy.yml`](.github/workflows/common-policy.yml) | Dates of scanner ignores, workflow policy, and silent schedules in one job |
| [`common-deviation-reminder.yml`](.github/workflows/common-deviation-reminder.yml) | One issue for each deviation that is close to its review date |
| [`common-main-health.yml`](.github/workflows/common-main-health.yml) | One issue while a workflow fails on the default branch |
| [`common-green-main.yml`](.github/workflows/common-green-main.yml) | Hold a release until the default branch is green at its commit |
| [`common-scan-upload.yml`](.github/workflows/common-scan-upload.yml) | Send the scan reports of the default branch to a findings server with the job's identity token |
| [`common-guardrails-report.yml`](.github/workflows/common-guardrails-report.yml) | Report the guardrail deviations of a release tag to Forseti |
| [`common-eol-watch.yml`](.github/workflows/common-eol-watch.yml) | One issue for each version in use that is close to its end of life |
| [`common-version-preflight.yml`](.github/workflows/common-version-preflight.yml) | Version sources against each other and against the release tag |
| [`common-release-rehearsal.yml`](.github/workflows/common-release-rehearsal.yml) | The build side of a release on a pull request. Publishes nothing |
| [`common-release-verify.yml`](.github/workflows/common-release-verify.yml) | Assets, checksums, signatures, provenance, and image digests of a published release |
| [`common-client-contract.yml`](.github/workflows/common-client-contract.yml) | Contract lock and generated client of an HTTP API |
| [`common-tenant-outsider.yml`](.github/workflows/common-tenant-outsider.yml) | Every documented API route as a user of another tenant |
| [`common-hermetic-tests.yml`](.github/workflows/common-hermetic-tests.yml) | Tests without a network, and with a moved clock |
| [`common-secret-leak.yml`](.github/workflows/common-secret-leak.yml) | Marked values in a database dump, container logs, and mail |
| [`common-migration.yml`](.github/workflows/common-migration.yml) | Upgrade of a database with rows, and a replay of new migrations |
| [`common-restore-check.yml`](.github/workflows/common-restore-check.yml) | A backup of a seeded stack, restored into an empty one, with the rows compared |
| [`common-canary.yml`](.github/workflows/common-canary.yml) | Counts of a live service against a floor, on a schedule |
| [`common-python-scripts-test.yml`](.github/workflows/common-python-scripts-test.yml) | Tests, coverage, and ruff for a few Python helper scripts |
| [`common-config-lint.yml`](.github/workflows/common-config-lint.yml) | YAML, JSON, TOML, JSON Schema, nginx, Caddy, and systemd files |
| [`common-suppression-diff.yml`](.github/workflows/common-suppression-diff.yml) | Fail a diff that adds a suppression or lowers a gate |
| [`common-required-jobs.yml`](.github/workflows/common-required-jobs.yml) | Fail unless every needed job succeeded or was skipped, and at least one ran |

See [docs/workflows.md](docs/workflows.md) for inputs, secrets, the caller-permission
matrix, and examples.

GHCR package visibility and Actions access are manual (API PATCH returns 404).
Dispatch [`.github/workflows/ghcr-package-visibility.yml`](.github/workflows/ghcr-package-visibility.yml)
to print the UI steps for a package.

### Caller example

```yaml
jobs:
  infra:
    # Runs on a Dependabot pull request too, with the job token (CI-024).
    uses: pirlruc/commondevops/.github/workflows/common-infra-lint.yml@<sha>
    with:
      blocking: true
      scripts_ref: <sha>
    secrets:
      checkout_token: ${{ secrets.COMMONDEVOPS_READ_TOKEN }}
```

## Local parity

```bash
sh scripts/check-ci-local.sh
# Runs the jobs of devops-ci.yml here and names each job that only GitHub can run.
# Another repository: sh scripts/run-ops-local.sh .github/workflows/ci.yml
```

## Toolchain images

| Image | Contents | Docs |
|-------|----------|------|
| `ghcr.io/pirlruc/ci-lint` | actionlint, hadolint, shellcheck, zizmor, yamllint, gitleaks, semgrep. Debian owns the unsuffixed tag. Alpine is `-alpine` and does not include semgrep | [Hub](docs/docker-hub-ci-lint.md) · [GHCR](docs/github-packages-ci-lint.md) |
| `ghcr.io/pirlruc/ci-supply-chain` | syft, grype, trivy, grant. Alpine owns the unsuffixed tag. Debian is `-debian` | [Hub](docs/docker-hub-ci-supply-chain.md) · [GHCR](docs/github-packages-ci-supply-chain.md) |
| `ghcr.io/pirlruc/ci-iac` | OpenTofu, tflint, sops, age, ansible-lint. Debian only. Published with release 5.6.1 | [Hub](docs/docker-hub-ci-iac.md) · [GHCR](docs/github-packages-ci-iac.md) |

Built via [`ci-lint-image.yml`](.github/workflows/ci-lint-image.yml),
[`ci-supply-chain-image.yml`](.github/workflows/ci-supply-chain-image.yml), and
[`ci-iac-image.yml`](.github/workflows/ci-iac-image.yml)
using [containerdevops](https://github.com/pirlruc/containerdevops).
Both `ci-lint` and `ci-supply-chain` publish Debian and Alpine variants.
From 5.3.0, Debian owns the unsuffixed `ci-lint` tags. Alpine owns the
unsuffixed `ci-supply-chain` tags. `ci-iac` is Debian only.

## Submodules

| Path | Remote | Pin |
|------|--------|-----|
| `docs/guardrails` | <https://github.com/pirlruc/guardrails.git> | tag `1.23.0` |
| `.github/scaffold` | <https://github.com/pirlruc/github-scaffold.git> | tag `1.23.0` |

```bash
git submodule update --init --recursive
bash .github/scaffold/scripts/sync-templates.sh
```

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
