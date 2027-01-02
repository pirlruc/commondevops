# AI agent handoff — commondevops

## Identity

| Field | Value |
|-------|-------|
| **Folder** | `ops/commondevops/` |
| **Remote** | <https://github.com/pirlruc/commondevops> (public). Image publishes are finished. The owner can set the repo private. Do not change visibility from an agent session. |
| **Branch** | `main`. Release **v6.34.0**. Guardrails **1.23.0** (`dbf920f7bdf22f763221895a05be995aa1bb6bc5`). Scaffold **1.23.0** (`6147210a9d803e4d94833f325843cd50dc27fa9b`), infra archetype. |
| **Role** | Reusable GitHub Actions for infra lint, secrets/SAST, supply-chain, Scorecard, OpenTofu, SOPS, release + `ci-lint` / `ci-supply-chain` / `ci-iac` images |
| **Type** | CI infrastructure |

## Scope

Owns `.github/workflows/common-*.yml`, `devops-ci.yml`, `devops-security.yml`,
`ci-lint-image.yml`, `ci-supply-chain-image.yml`, `ci-iac-image.yml`, `scripts/`,
`docker/ci-lint/`, `docker/ci-supply-chain/`, `docker/ci-iac/`. Consumers pin `pirlruc/commondevops@<sha|tag>` and pass
matching `scripts_ref` + `checkout_token`. `common-doc-verify.yml` /
`common-scaffold-verify.yml` ship in 4.1.0; older pins do not have them.

Companion: [containerdevops](https://github.com/pirlruc/containerdevops)
**6.27.0**, which the workflows here pin. Callers compose GHCR
refs from `handoff_package` + `digest`.
`common-doc-verify.yml` / `common-scaffold-verify.yml` shipped in **4.1.0**
(`dcd9ca1c4eb8faedba170fef5dbecc61d7b284b3`) and remain. Callers must re-pin
after **5.1.2**; `scripts_ref` must match. The repository is
public, so `checkout_token` is optional.

## Delivery status

| Phase / epic | Status |
|--------------|--------|
| CMN-001…CMN-012 | Done |
| CMN-WF-001 — Trivy ignore + posture scan | Done |
| CMN-WF-002 — release_token + registry rescan | Done |
| CMN-SC-001 — install hardening + pin + prompt | Done |
| CMN-IMG-001 — Alpine ci-supply-chain variant | Done (`3.0.0`) |
| CMN-IMG-002 — Remove docker/ci-base | Done (`3.0.0`) |
| CMN-IMG-003 — Alpine ci-lint variant | Done (`4.0.0`) |
| CMN-WF-003 — Alpine check-ci-docker.sh POSIX sh | Done (`4.1.0`) |
| CMN-DOC-001 — Caller-contract docs | Done (`4.1.0`); T1 was already 2.4.4 |
| CMN-PIN-001 — guardrails 1.6.0 pin | Done (this wave) |
| CMN-WF-004 — single POSIX runner via scripts_ref | Done (this wave) |
| CMN-TOFU-001 — ci-iac + common-tofu-verify | Done on `feature-image-docs` (release 5.4.0) |
| CMN-SOPS-001 — common-sops-verify, no Age key | Done on `feature-image-docs` (release 5.4.0) |
| CMN-DOC-003 — README rows | Done on `feature-image-docs` |
| CMN-LINT-003 — doc-verify lint defaults | Done (`6.0.0`) |
| CMN-RECON-002 — done-vs-open on the default branch | Done (`6.0.0`) |
| CMN-TOK-001 — no Dependabot secret as checkout_token | Done (`6.0.0`) |
| CMN-REL-004 — skip an image release with no `docker/` diff | Done (`6.0.0`) |
| CMN-ENV-001 — publish environment and SARIF switch | Done (`6.1.0`) |
| CMN-DEP-001 — dependency review workflow | Done (`6.2.0`) |
| CMN-BUF-001 — buf lint and breaking | Done (`6.3.0`) |
| CMN-BUF-002 — push compares against a SHA | Done (`6.4.0`) |
| CMN-CRED-001 — keep GHCR credentials | Done (`6.4.0`) |
| CMN-SWIFT-001 — Swift package CI | Done (`6.4.0`) |
| CMN-PERM-001 — no write scope on check workflows | Done (this wave; SARIF upload stays on supply-chain and scorecard) |
| CMN-RUN-001 — `runs_on` on documentation callers | Done (already on the five workflows; recorded in `docs/workflows.md`) |
| CMN-HYG-001 — doc hygiene check | Done (this wave; tag with 6.7.0) |
| CMN-PY-001 — Python profile gate | Done (`6.19.0`) |
| CMN-SECORCH-002 — Reusable security orchestrator + containerdevops 6.16.0 | Done. The owner deleted the 11 stale configurations on 2026-12-21 |
| CMN-CALLER-001, CMN-GATE-002, CMN-DRIFT-002, CMN-SUPP-003, CMN-ALERT-001, CMN-SKIPNEEDS-001, CMN-CONC-003, CMN-INREF-001, CMN-LINKLINT-001, CMN-REL-001, CMN-OPENAPI-001, CMN-SELFPACK-001 | Done (`6.21.0`) |
| CMN-MCP-001, CMN-DIVE-001, CMN-GITLEAKS-001, CMN-IACGO-001 | Done (`6.22.0`). No deviation is open |
| CMN-RECON-003, CMN-SECORCH-003, CMN-ARTNAME-001, CMN-NESTED-001, CMN-REL-002, CMN-PARITY-002, CMN-HARNESS-001 | Done (`6.24.0`) |
| CMN-LIVE-001, CMN-POLICY-001, CMN-GRCHECKOUT-001, CMN-REVIEWDUE-001, CMN-PREFLIGHT-001, CMN-VERSION-001, CMN-RELCHECK-001, CMN-REHEARSE-001 | Done (`6.25.0`) |
| CMN-CONTRACT-001, CMN-CLIENT-001, CMN-TENANT-001, CMN-HERMETIC-001, CMN-LEAK-001, CMN-MIGRATE-001, CMN-CANARY-001, CMN-PYTEST-001, CMN-CFG-001, CMN-ACTEST-001 | Done (`6.26.0`) |
| CMN-RESCANREF-001 | Done (`6.27.0`) |
| CMN-TENANT-002, CMN-PYTEST-002, CMN-RESCANREF-002, CMN-RELCHECK-002, CMN-HARNESS-002, CMN-TOOLPIN-002 | Done (`6.28.0`) |
| CMN-REQUIRED-001 | Done (`6.28.0`). The default-branch ruleset requires `required / aggregate` since 2026-12-21 |
| CMN-CONCNAME-001, CMN-GATEINT-001, CMN-PUBSAFE-001 | Done (`6.29.0`) |
| CMN-LISTALL-001, CMN-HARNESS-003, CMN-LOCKCHK-001, CMN-FLEETLIVE-001, CMN-IMGGUARD-001, CMN-VISIBILITY-001 | Done (`6.30.0`). CMN-DIGESTPOLL-001 rejected: the wait sits inside a bounded write and read-back loop |
| CMN-RESCANPR-001, CMN-HARNESSMODE-001, CMN-SWEEP-001 | Done (`6.31.0`). The sweep lists only; a deletion needs `delete: true` and the maintainer's decision |
| CMN-LEAKLOGIN-001, CMN-REFGUARD-001, CMN-RETAINPOL-001, CMN-VENDORPIN-001, CMN-LOCALNEEDS-001, CMN-SKIPLIST-001, CMN-SBOMIN-001, CMN-TENANTIDS-001, CMN-EOLWATCH-001, CMN-DRPARITY-001 | Done (`6.33.0`) |
| CMN-DEPBOTSKIP-001 | Done (`6.35.0`). `common-secrets-sast` and `common-infra-lint` scan Dependabot pull requests with the job token |
| CMN-DEPACTIONS-001 | Open. T1 is done; T2 (ci-lint and ci-iac as uv projects) is built in wave 22 and waits for a Dependabot run of both uv entries on GitHub |
| CMN-JOBSHA-001 | Done 2027-01-02. CI-034 deviation retired with the guardrails 1.25.3 pin (GR-JOBSHA-001) |
| CMN-IMGVERIFY-001 | Done in containerdevops 6.22.0 as `verify_prefixes` of `container-compose-rescan.yml` |
| Wave 22 (v6.36.0, prepared on `feature-wave22`): CMN-OASMAJOR-001, CMN-OWNPKG-001, CMN-REQNAME-001, CMN-LINKCONV-001, CMN-PRIVSUB-001, CMN-MAINHEALTH-001, CMN-SYNCRACE-001, CMN-PKGTOKEN-001, CMN-DEPLICENSE-001, CMN-LEAKSCOPE-001, CMN-ISSUESVENDOR-001 | Done. CMN-AUDIT22-001 T1–T13 done |
| Wave 22, open after the release | CMN-REPORT-001, CMN-TAGGLOB-001, CMN-SCANUPLOAD-002-T1, CMN-SCHEDLIVE-001, CMN-PIN-020 wait for a run on GitHub; CMN-BOTCHECKS-001 (whole-job skips write no summary, no real Dependabot PR yet); CMN-ORPHAN-001 (the reminder author check belongs to github-scaffold); CMN-BLOCKDEF-001 (default true in the next major); CMN-NJORD-001-T3 (image push guard, needs containerdevops 6.28.0) |

## Pins

| Component | Ref |
|-----------|-----|
| guardrails submodule | tag **1.25.3** → `766ecdc1ba800c2e387363c84f0e68f74ece227e` |
| github-scaffold submodule | tag **1.25.4** → `dc4d338a0062671ee3e21fb945ca6c7edddd2408` |
| methodologies (links only; not a submodule) | tag **1.19.0** |
| containerdevops (all `uses:` and `scripts_ref`) | tag **6.27.0** → `ddad4e921bbc52089d9b18ca6f1886cf6a3065ef` |
| actions/checkout | `3d3c42e…` (v7.0.1) |
| `ghcr.io/pirlruc/ci-lint` (debian, unsuffixed) | `6.22.0` index `sha256:b8fe6f88d6d5bdc5e574e2125792a64adefa78e30d1955b2acd20e58aff6d77c`. Actions amd64 `sha256:2794301842c92ac6c63b75bdae7ca4f833f4cc4d20ca28b23664bf0414af38b3`. |
| `ghcr.io/pirlruc/ci-lint` (alpine) | `6.22.0-alpine` index `sha256:4ab44a2b4b58602b5d5e7c3bb325cd6c5089554400d6340c81c304a9b3b4b5d2`. Actions amd64 `sha256:127225b8d9093c27d65cd2530eceb55b17b47dfea32f54634296ba1550668fb1`. |
| `ghcr.io/pirlruc/ci-supply-chain` (alpine, unsuffixed) | `6.22.0` index `sha256:6b451aebd6111ee1481f8deb1d5ee115e807befa4365a05ba40b18400f1ab118`. Actions amd64 `sha256:464d8a20de5ec25e493d845eaca52a0fd25b98aedf349689a4e2ef36742a8e8d`. |
| `ghcr.io/pirlruc/ci-supply-chain` (debian) | `6.22.0-debian` index `sha256:c73961a206f7125d6e8f36b194f0a7b05cd75be85b4e861cf8bfd7749525b0ff`. Actions amd64 `sha256:9fd6f9e490cd81c60a4e8f71d31467f461ae3b075bda9c19f5eb05212e72fe47`. |
| `ghcr.io/pirlruc/ci-iac` | `6.22.0` index `sha256:42a96fe97bb38792bf26b89597743c89333440ff65d821a6f2e43e3c614cb231`. Actions amd64 `sha256:3c5a74fbd056eaad2c3df1302a1a61e31e55ad9c18eceaaaedaa9ad538ea001b`. |
| Release (reusables) | **v6.35.0**; v6.36.0 is prepared on `feature-wave22`. Read the commit with `git rev-list -n1 <tag>`. |
| Release (images) | ci-lint, ci-supply-chain, and ci-iac **6.22.0**. All signed with cosign 3. |

## Local image sizes / posture (2026-08-12, `du -sxm /`)

| Image | Rootfs | Posture (os+library, no ignore) | Notes |
|-------|--------|----------------------------------|-------|
| ci-lint debian | ~545 MB | 28 HIGH / 4 CRITICAL (20 OS) | `size_class: ci_toolchain` |
| ci-lint alpine | ~752 MB | 12 HIGH / 0 CRITICAL (0 OS) | **owns unsuffixed** |
| ci-supply-chain debian | ~575 MB | — | `size_class: ci_toolchain` |
| ci-supply-chain alpine | ~722 MB | — | owns unsuffixed |

## Commands

```bash
sh scripts/check-ci-local.sh                         # runs devops-ci.yml here, about 25 s
PYTHON=.venv/bin/python sh scripts/run-script-tests.sh
.venv/bin/python scripts/caller_harness.py local     # every reusable from a second repository
.venv/bin/python scripts/caller_harness.py push      # the same on GitHub, before a tag
PYTHON=.venv/bin/python sh scripts/check-python-profile.sh
COMMONDEVOPS_CI_IMAGE=ci-lint:alpine-local COMMONDEVOPS_DOCKER_STEPS="actionlint shellcheck hadolint zizmor yamllint" \
  sh scripts/check-ci-docker.sh
docker build -t ci-lint:alpine-local -f docker/ci-lint/Dockerfile.alpine docker/ci-lint
docker run --rm ci-lint:alpine-local echo ok
docker run --rm --user root --entrypoint sh ci-lint:alpine-local -c 'du -sxm /'
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD/docker/ci-lint/.trivyignore.yaml:/tmp/.trivyignore.yaml:ro" \
  aquasec/trivy:0.73.0 image --pkg-types library --severity HIGH,CRITICAL \
  --ignorefile /tmp/.trivyignore.yaml ci-lint:alpine-local
python3 .github/scaffold/scripts/issues-sync.py \
  --repo pirlruc/commondevops --yaml docs/issues.yml --dry-run
```

## Known pitfalls

- **Dependabot policy:** the checker is the caller's, from `scripts/` or the private `.github/scaffold`. **Open until the first GitHub run:** it must show that `GUARDRAILS_READ_TOKEN` reads `pirlruc/github-scaffold`. If it cannot, the scaffold checkouts of `docs / verify` and `script-tests` and the vendored-copies check of `workflow-policy` fail. A Dependabot run needs the token as a Dependabot secret, or it leaves the policy check out with a notice. The checker reads `exclude-newer` only from the root `pyproject.toml`.
- **Dependabot and a job image:** `secrets-sast` and infra lint log in with the job token on a Dependabot run. An image that only `container_token` can pull would fail there, so the job's own `if:` still skips a Dependabot run whose `container_image` starts with `ghcr.io/pirlruc/` (the default included); a public image gets the scans. A fallback to the runner (`image: ''`) was not taken: it edits the `image:` line, and the suppression check then asks for a cited deviation for its `zizmor` comment. The harness runs on a push, so `scripts/test_dependabot_scans.py` covers the author. No real Dependabot run of 6.35.0 is observed yet.
- **Dependabot and a job-level skip:** `common-release`, `common-release-sign` and `common-scorecard` keep it. `common-codeql` and `common-client-contract` run; `scripts/test_dependabot_jobs.py` covers the author. No real Dependabot run of either is observed yet.
- **Leak check and other jobs:** containers that exist before the test command are never read. One that another job creates during the command counts as this job's, because Docker does not record who started it.
- **Missing event field:** a GitHub expression turns null and false into 0, so `github.event.repository.private == false` is true when the field is missing. Read the visibility from the API (`gh api repos/<repo> --jq .visibility`) and treat an error as not public.
- **Hash-lock resolution:** pip ignores `--python-version` for environment markers. `check_hash_locks.py` makes an empty uv venv of the target Python and runs `uv pip install --dry-run --require-hashes` against it. A lock compiled with `--override` and installed with `--no-deps` does not resolve this way, so `scripts/requirements.txt` is not listed.
- **Commit of a called workflow:** `github.workflow_sha` is the caller. `job.workflow_sha` is the called file. actionlint 1.7.12 does not know that key, so the workflows read it from `toJSON(job)` into the step output `pin`. With `sha`, `head`, `commit`, or `ref` in the name, also in a `fromJSON` path, CodeQL reports an untrusted checkout. To see its findings before a push, unpack the `codeql-bundle-linux64` release of github/codeql-action into a cache folder, then run `codeql database create` with `--language=actions` and analyze with `actions-security-extended.qls` (about 15 seconds).
- **Own action in a reusable:** actionlint rejects `$/path`, and zizmor rejects `./path`. Pin the action by commit. After a change to an action, commit it first and then move the pins in the workflows.
- **A reusable with only `workflow_call`:** CodeQL knows no trigger event for it, so it treats every expression as untrusted and reports the self checkout at `steps.self.outputs.pin` (`actions/untrusted-checkout/medium`). Declare `workflow_dispatch` too, as `docs/workflows.md` requires. The CMN-SCANUPLOAD-001 PR hit this.
- **Local jobs and a private image:** each local job has its own home, and the credential helper of Docker Desktop does not work there. Mark such a harness call `github_only`.
- **Harness actor and issues:** `actor` and `open_issues` in a case run only in `caller_harness.py local`. The harness caller has its own `docs/issues.yml` and a small `docs/guardrails` pack, and its deviation has a far review date, because validating the manifest fails on a past one.
- **Dependabot and scaffold verify:** a Dependabot run of `common-scaffold-verify` does not check `docs/guardrails` out, and `issues-sync.py` then fails with "no guardrails.md" in a caller that has `docs/guardrail-deviations.yml` (seen in the code, not in a real run). It belongs to CMN-BOTCHECKS-001.
- **Maintainability average:** `check-python-profile.sh` is at 60.03 against the floor 60 (2027-01-02). A new script or test module that scores low turns the gate red, also through a merge of two branches that each pass.
- **Harness inputs:** give one call of each reusable a value with a slash. The 6.24.0 harness used plain words only and missed a wrong artifact name.
- **New job in `devops-ci.yml`:** add it to `needs` of `required`, or `check_workflow_jobs` fails.
- **Shared issue code:** `scripts/tracking_issues.py` opens, updates, and closes the issues of a scheduled job by a marker in the first line. `deviation_reminder.py` and `check_eol.py` use it.
- **New reusable workflow:** add a passing and a failing case to `fixtures/harness/cases.yml`, or the tests fail. Add a new module to `COVERED` in `scripts/run-script-tests.sh`.
- **Local runner:** it skips steps that use `apt-get`, `sudo`, or `docker login`, and it names jobs with a write scope, a matrix, or a macOS runner. Docker Desktop does not share `/tmp`, so its work folder is under `~/.cache/commondevops-local`.
- **syft licenses:** `licenseConcluded` is always `NOASSERTION`. The license is in `licenseDeclared`.
- **Helper scripts in a reusable:** a `common-*.yml` step runs scripts from `_commondevops/`, never from `scripts/`. The caller has no such file. `scripts/test_cross_repo_scripts.py` checks this. A self-test in this repository cannot show the fault.
- **`github.event_name` in a called workflow** is the event of the caller. A dispatch branch in a concurrency group also compares `github.workflow` with the workflow's own name.
- **A new job permission breaks callers:** GitHub checks every job at startup, also a skipped one. That is why the dismissed-alert check is in the orchestrator and not in `common-suppression-diff`.
- **Scaffold sync** overwrites `scripts/check-submodule-pins.sh` with a version that does not check the scaffold pin. Restore this repository's version and edit the pins.
- **Suppression checker:** callers vendor exactly seven modules. Do not add an eighth.
- **Average maintainability index (PY-CPLX-002):** the margin over 60 is small (60.24 on wave 22). The gate measures test files with production files: tests average about 56 and the rest about 65. Radon gives much weight to the share of comment lines, so a shorter test changes its score little, and a three-line docstring changes it a lot. Share setup through `scripts/script_testing.py`.
- **Vendored copies:** `check_vendored_copies` compares copies of repositories that the workflows pin. The scaffold is private, so CI compares its copies with the `scaffold_token` secret.
- **`scripts_ref` guard:** the step "Require an immutable scripts_ref (CI-034)" is POSIX sh, because some job images have no bash. `scripts/test_scripts_ref_guard.py` keeps every copy equal. The caller harness sets `scripts_ref` itself, so it has no case with a branch name.

- **Reusable `github.sha`:** inside a called workflow, `github.sha` is the caller commit. A cross-repo caller passes `scripts_ref` equal to the `uses` pin (CI-034). The cosign verify container does not see the host docker login. Pass `REGISTRY_TOKEN`. Verify the signature after sign, and the attestation only after the provenance push.
- **Release digest append:** `common-release-digests.yml` runs inline with no checkout (`scripts/append-release-digests.sh` was removed); `scripts_ref` is deprecated and ignored (emits a warning when non-empty) so the `uses:` pin is the only revision that runs. It logs in to GHCR with `GH_TOKEN` (`packages: read`) because anonymous `imagetools inspect` of `ci-lint` returns 401. Do not pass the index digest to awk as `-v index=`; gawk reserves `index`. A tag `v6.7.0` is inspected as `6.7.0` because the publish tags drop the leading `v`. Sections are keyed per image repository (`## Image digests: <repo>`) and the step re-reads and retries after `gh release edit` to recover from concurrent sibling writers. 6.0.1 did not republish, so the 6.0.0 Release carries the 6.0.0 `ci-lint` digests. `ci-supply-chain` and `ci-iac` 6.0.0 scans failed, so those tags were not published.
- **CodeQL reusable workflow untrusted checkout:** in a reusable workflow whose only trigger is `workflow_call` and that has no in-repo caller, CodeQL resolves no trigger events, treats every `${{ }}` expression as untrusted, and treats the job as non-privileged. CodeQL also treats inputs or step outputs named `*ref*`, `*sha*`, or `*head*` feeding a checkout `ref:` as pull-request heads regardless of trigger. Even with an in-repo caller, a bare `ref: ${{ inputs.<*ref*|*head*|*branch*> }}` checkout is flagged as a PR-head checkout by heuristic, turning any later `python x.py` or `pip install -r` into a cache-poisoning/untrusted-checkout alert; use the compound form `inputs.scripts_ref || github.sha` (as `common-scaffold-verify.yml` does) so CodeQL traces `scripts_ref` through callers by data flow instead. Avoid expression-driven checkouts in callerless `workflow_call`-only reusables.
- **Size class:** CI toolchain images pass `size_class: ci_toolchain` so
  container-build reads `ci_image_max_size_mb` (2000, DOCKER-PERF-002). Do not
  re-record DOCKER-PERF-001 deviations for ci-lint / ci-supply-chain.
  REL-CHG-001 is closed by root `CHANGELOG.md`. Unsigned private publish is
  recorded as SC-SIGN-001 / SC-PROV-001.
- **v6.18.0 release digests:** the image runs call `common-release-digests` through
  the containerdevops pipeline, whose nested pin was still commondevops v6.16.1.
  That writer replaces the bare section, so the three concurrent runs left only
  ci-supply-chain; ci-iac wrote nothing because the pipeline's `release-digests`
  `if:` lacks `!cancelled()` and a skipped `publish-alpine` skips it. The v6.18.0
  notes were repaired by hand from the publish logs (each publish log shows
  `copying <amd64>` then `pushing <index>`). Both are fixed: the v6.22.0
  release has all three sections.
- **Signatures are GHCR-only:** the publish signs and attests
  `ghcr.io/<owner>/<image>@<digest>`. Docker Hub carries the same digest without
  signatures, so verify Hub pulls against `ghcr.io`. The signer identity is
  containerdevops `container-publish.yml`, not a commondevops workflow. The packages
  are private, so an anonymous local `cosign verify` returns 401.
  Images up to 6.22.0 have a signature on the `linux/amd64` digest only, not on
  the digest of the tag. The next image release signs both (containerdevops 6.20.0).
- **buf and `.git`:** `common-buf` runs at the repository root and passes the
  directory, because buf reads `.git` for the breaking check.
- **OpenSSL in the images:** the DHI bases ship 3.5.10. Do not upgrade it in a
  final stage again: the replaced files stay in a lower layer and cost dive
  efficiency. Each Dockerfile fails when an older base comes back.
- **tflint and x/crypto:** tflint imports `golang.org/x/crypto/openpgp`, which
  x/crypto 0.60 removed. The ci-iac stage holds x/crypto at 0.59 with a
  `replace`. To test that code path, set `signature = "pgp"` in the plugin
  block; tflint prefers the release attestation otherwise.
- **age stays at 1.3.2:** from 1.4.0 `age-keygen` creates post-quantum keys by
  default. Check that sops accepts them before a bump.
- **Caller permissions:** reusable workflows cannot escalate. Build callers must
  grant `packages: write` (ephemeral GHCR handoff) or the run dies at
  **startup_failure**. Scan callers of a `ghcr.io/` image must grant
  `packages: read` and compose
  `ghcr.io/<owner>/<handoff_package>@<digest>` (do not pass `image_ref`:
  Actions strips it when `DOCKERHUB_USERNAME` equals the owner).
  Do **not** delete published GHCR versions; PR cleanup may delete `ci-run-*`
  only when that is the version's sole tag.
- **ignorefile:** blocking scans pass per-image files under `docker/ci-*/`. Posture
  scans must set `ignorefile: none` (containerdevops ≥ 2.2.0) or the caller-root
  fallback silently filters findings. Root `.trivyignore.yaml` was removed.
- **Variant jobs:** direct `container-build`/`container-scan` callers need unique `artifact_name`, `results_artifact`, and `sarif_category` (containerdevops ≥ 2.3.0). From containerdevops `6.16.0`, `container-image-pipeline.yml` derives those names from `image_name` (Debian unsuffixed, Alpine `-alpine`).
- **Debian owns unsuffixed `ci-lint` tags.** Alpine ci-lint has no semgrep
  (no musllinux wheel). Parallel calls of `common-secrets-sast` or
  `common-infra-lint` in one run must pass a distinct `concurrency_suffix`
  or GitHub cancels the extras.
- **CMD is `sh`:** Alpine DHI has no bash. All toolchain images use `CMD ["sh"]`
  and `/bin/sh` in passwd. Do not restore `bash`.
- **Job-container git:** ci-lint and ci-supply-chain do not ship git. The job
  mounts the runner's `/usr/bin/git`, `/usr/lib/git-core`, and the
  libcurl-gnutls closure. `git-remote-https` from git 2.55 fails without
  `libcurl-gnutls.so.4` and `libunistring.so.5`. Do not overlay the image's
  libc or libssl. Sparse checkout of a second repository fails inside that
  container (`ENOENT` on `.git/info/sparse-checkout`); those jobs check out
  the scripts tree in full. Inside the container, `${{ github.workspace }}`
  in a `run` script is the host path; use `$PWD` after the step's working
  directory is the workspace. Do not apt-get install git, and do not publish
  a new image to add it.
- **shellcheck/gitleaks on Alpine:** no DHI alpine tag; copy static Debian donors.
- **OCI labels:** pass `image_title` / `image_description` into containerdevops
  publish or the package page shows the repository description. Hub Overview needs
  `dockerhub_readme` + Hub token with read/write/delete (admin) scope.
- **Private `checkout_token`:** Cross-repo callers need contents:read on this repo.
- **`scripts_ref`:** Must match the `uses:` pin.
- **License gate:** thresholds vendored at `scripts/supply-chain.profile.thresholds.yml`.
  Default engine is **grant**.
- **Publish / release_token:** cut releases with a PAT (`GITHUB_TOKEN`-created
  releases do not trigger workflows). Pass `secrets.release_token` into
  `common-release.yml` when the release-event chain matters.
  `release_artifact` downloads an artifact uploaded earlier in the **same**
  run (`needs:` the build job). It is not a previous run. `release_files`
  filters by path or basename. Checksums are regenerated; do not ship a
  hand-written `.sha256` inside the artifact.
- **Signing:** keep `sign: false` while private.
- **DHI `status.d`:** after `apt-get purge` of `-dev` packages, also delete
  `/var/lib/dpkg/status.d/<pkg>` or Trivy reports phantom linux-libc-dev CVEs.
- **Size gate:** measure with `du -sxm /`, not `docker inspect .Size` (store-dependent).
- **semgrep lock:** `scripts/ci-overrides.txt` overrides the mcp and wcmatch pins. Install both locks with `--no-deps`. See [scanner-exceptions.md](scanner-exceptions.md).
- **Dependabot registries:** personal private repos need `registries:` wired to
  Dependabot secrets (`DEPENDABOT_GITHUB_TOKEN`, `DOCKERHUB_*`). Without them,
  updates fail with 401/403 on private submodules, reusable workflows, and `dhi.io`.
- **install-common-tools.sh:** versions + SHA256 digests are manual (not Dependabot).
- **Local vs Actions:** nested `workflow_call` composition is not exercised by `act`
  (not installed). Prefer `actionlint`/`zizmor`/disposable install tests before push.
- **GHCR inspect locally:** packages:read often missing on user tokens → 403; use
  Actions publish logs for digest/tag verification.
- **Quota (2026-09-15):** leftover `container-image-*` Actions artifacts were
  deleted. Image builds inherit containerdevops BuildKit
  `cache-to: type=gha,mode=min`. Do **not** delete published GHCR/Hub tags or
  bulk-delete GHA cache entries.

## Suggested next work

1. Merge `feature-wave22` and release v6.36.0 with the image rebuild, then the digest write-back release. The first GitHub run must show that `GUARDRAILS_READ_TOKEN` reads github-scaffold (`docs / verify`, `script-tests` and `workflow-policy` fail otherwise), and it is also needed as a Dependabot secret.
2. After the release: sync the issues, then review the stale issue bodies (57 in the wave 22 dry run) and sync them with `--update`.
3. Pin containerdevops 6.28.0 when it is released, for the Docker Hub push guard of the image workflows (CMN-NJORD-001-T3).
4. The scheduled workflows stopped starting in autumn 2026; `schedule-liveness.yml` now reports it. Re-registering them needs the owner.
5. Keep an eye on PY-CPLX-002: the average MI of `scripts/` was close to the floor of 60 during wave 22.

## Recent history

- 2027-01-02: **v6.36.0** prepared on `feature-wave22` (ops wave 22): Apache-2.0 licence, `runs_on` on every reusable Linux job, guardrails 1.25.3 and scaffold 1.25.4, the 2026-12-27 audit fixes (CMN-AUDIT22-001), the DefectDojo reports of zizmor, pip-audit, bandit, mobsfscan, dockle and CycloneDX, `common-guardrails-report`, `common-main-health`, `common-green-main`, `schedule-liveness.yml`, the Dependabot policy check, and the image refresh with uv locks.
- 2027-01-02: `feature-wave22-deppolicy` adds `run_dependabot_policy` to `common-doc-verify` and `ops-repo-ci`, turns it on here with a `scaffold_token`, and gives the vendored-copies check that token (CMN-AUDIT22-001-T13). Not released, and not yet run on GitHub.
- 2027-01-01: **6.35.0** prepared on `feature-depbotskip` (docs_repos_wave_10): Dependabot pull requests run `secrets-sast` and infra lint (CMN-DEPBOTSKIP-001), and three new Epics and three amendments are in `docs/issues.yml`. Not tagged yet, and the issues are not synced.
- 2026-12-30: **v6.34.0** (docs_repos_wave_8) adds `common-scan-upload`, which sends the report artifacts of a default-branch run to DefectDojo with the job's identity token (CMN-SCANUPLOAD-001). It adopts 19 orphan Epics that other waves had filed into this repository without the manifest. No image was republished.
- 2026-12-23: **v6.33.0** (ops wave 21) refuses a branch name as `scripts_ref` in every reusable, adds `common-eol-watch` and `common-restore-check`, an SBOM input, tenant identities, `check_vendored_copies`, an artifact retention rule, and local runs of calls with `needs`. Pins containerdevops 6.27.0. No image was republished.
- 2026-12-23: **v6.32.0** gives `common-secret-leak` an optional registry login (`container_login` with the job token, or `container_token`), and the job requests `packages: read` (CMN-LEAKLOGIN-001-T1). A token passed from a caller keeps only the reusable job's permissions.
- 2026-12-22: **v6.31.0** (ops wave 16) adds `check_rescan_parity` to `ops-repo-ci`, accepts `modes` in the harness case file, lists stale `ci-run-*` versions with the containerdevops registry sweep, and moves every containerdevops pin to 6.25.0. No image was republished.
- 2026-12-22: docs(issues): file CMN-HARNESSMODE-001 and CMN-SWEEP-001, and document the two Python script tiers (CMN-SCRIPTSDOC-001).
- 2026-12-22: **v6.30.0** (ops wave 15) adds `common-fleet-liveness` and `common-image-guard`, resolves the hash locks in `ops-repo-ci`, reads the repository visibility from the API in the orchestrator, reads every line of four list inputs, and fixes the permission merge of the caller harness. No image was republished.
- 2026-12-21: **v6.29.0** (ops wave 12) signs the scheduled image rebuilds through containerdevops 6.24.0, reads every form of a scanner ignore, runs the suppression checker from the pin on request, and makes the artifact sweep fail when it cannot list (CMN-GATEINT-001, CMN-PUBSAFE-001). No image was republished.
- 2026-12-21: **v6.28.0** (ops wave 11) proves identifiers in the tenant check, rescans a rebuilt `latest`, opens the caller harness to other repositories, and adds the job `required`.
- 2026-12-21: **v6.27.0** lets a rescan entry name `release_image`. `scripts/newest_release_digest.py` reads the digest from the newest release that published the image, so only the images that jobs run in need a digest release. Pins containerdevops 6.22.0.
- 2026-12-21: **v6.26.0** adds eight reusables for contracts, tenants, data and configuration, and the `mock-api` action.
- 2026-12-21: **v6.25.0** adds five reusables for policy and releases and the `checkout-guardrails` action, and pins containerdevops 6.21.0.
- 2026-12-21: **v6.24.1** cleans `concurrency_suffix` for artifact names. 6.24.0 failed for a caller that passes a path.
- 2026-12-21: **v6.24.0** (ops wave 10) makes gates fail when they check nothing, installs the pinned tool instead of the one on the runner, and adds the local runner and the caller harness.
- 2026-12-21: **v6.23.0** (ops wave 8) pins containerdevops 6.20.0, fixes `common-buf` below the root, and makes four reusables fail when they have nothing to check (CMN-GATE-003).
- 2026-12-21: **v6.22.0** rebuilds the three images on Go 1.27.5 and the current DHI bases, overrides the semgrep pins, and retires both deviations. Both scans run without an ignore entry. **v6.22.1** writes the digests back.
- 2026-12-21: **v6.21.0** (ops wave 7, #488, #491, #492, #496) pins guardrails and scaffold 1.23.0, runs reusable helper scripts from the pinned checkout, closes the gaps in the suppression, horizon, digest, and threshold checks, and adds the workflow-job, alert, and signature checks.
- 2026-12-20: scheduled runs work again in this repository and in containerdevops (artifact sweep). None had landed since 2026-10-30.
- 2026-12-18: **v6.20.1** writes back `ci-lint` `6.20.0` digests (`2d96d343…` Debian, `65bb571a…` Alpine). **v6.20.0** (`91b2d06`, `CMN-WF-006`) rebuilt `ci-lint` on Go 1.27.5 + `klauspost/compress v1.20.5` and extended `check-sops-ciphertext.sh` / `common-sops-verify`, `common-ansible-verify`, `common-infra-lint`, and `common-tofu-verify`.
- 2026-12-07: `docs(issues)` files the wave-6 enforcement Epics for guardrails 1.20.0 (manifest only, no tag).
- 2026-12-06: **v6.19.0** (`feature-security-orchestrator-reuse`, `CMN-SECORCH-002`) makes `devops-security-orchestrator.yml` image lists optional (default `"[]"` with empty-list job guards and fail-closed `""`), deprecates `container_scripts_ref` in favor of literal containerdevops `scripts_ref` matching `uses:`, adds `blocking` (default `true`), forwards `checkout_token` to `secrets-sast` and `supply-chain`, pins containerdevops **6.16.0** (`b556d64`) across workflows and docs, renames `devops-security.yml` SARIF categories to match `container-image-pipeline` 6.16.0, documents the orchestrator in `docs/workflows.md`, and cuts 6.19.0 (including `CMN-PY-001`).
- 2026-12-06: **CMN-PY-001** (`feature-python-profile-gate`) enforces the org Python quality profile (`PY-CPLX-001`, `PY-CPLX-002`, `PY-DOC-001`, `PY-TEST-002`) via `scripts/check-python-profile.sh` and hash-locked `scripts/requirements-quality.txt` in `devops-ci.yml` and `scripts/check-ci-local.sh`, splits `check_suppressions.py` and `lint-doc-links.py` into helper modules, and adds a vendored-module preflight to `common-suppression-diff.yml`.
- 2026-12-06: **v6.18.2** pins containerdevops **6.15.1** (`b7b9c0d`) across all image, Hub, and security workflows and drops the deprecated `commondevops_ref` input on the three image callers (CI-034, REL-PUB-005). Workflow-only release (no `docker/` changes, no image republish).
- 2026-12-06: **v6.18.1** writes back the published 6.18.0 linux/amd64 digests to reusable defaults, `devops-security.yml`, and package docs (CI-062), and enables `verify_signature: true` on all five published rescans now that 6.18.0 is signed with cosign 3 (CMN-RESIGN-001).
- 2026-12-06: **v6.18.0** (`d9e2245`) republished ci-lint, ci-supply-chain, and ci-iac with OpenSSL 3.5.10 and cosign 3 signatures, pinned containerdevops 6.14.0, and landed Wave 6 workflow hardening.

- 2026-12-05: Wave 6 workflow hardening — `common-release-digests.yml` runs inline with no checkout, deprecates `scripts_ref`, writes per-repository `## Image digests: <repo>` sections with verify/retry (CMN-CHECKOUT-001); `devops-security.yml` moves permissions to the `security` job (CMN-PERM-002); `ops-repo-ci.yml` adds `check_workflow_policy` and `devops-ci.yml` runs `script-tests` on Python 3.13.
- 2026-12-05: Package docs pin the 6.16.0 linux/amd64 digests. Self-CI runs the ignore-horizon check against the pinned pack with `GUARDRAILS_READ_TOKEN`.
- 2026-12-05: **v6.17.1** passes `scripts_ref` and `verify_signature` through `devops-security-orchestrator`. **v6.17.0** adds that orchestrator and points the three image workflows at `container-image-pipeline`. The v6.17.0 tag skipped image publish. **v6.16.1** wrote the 6.16.0 digests back. **v6.16.0** replaced `github.com/blakesmith/ar` with the sbomify fork and cleared the expiring ignores.
- 2026-12-05: **v6.15.0** (`13a470fa`) pins guardrails 1.19.1 and scaffold 1.18.0. Security and Hub callers pin containerdevops 6.11.0 (`b6626ab`). Image workflows stay on 6.10.0 (`ae9dbee`).
- 2026-11-24: **v6.9.1** points image workflows and the scheduled rescan at containerdevops 6.8.0. `scripts/fetch-verified.sh` is the download helper (CI-054).
- 2026-11-23: **v6.8.0** pins guardrails 1.17.0, scaffold 1.14.0, and containerdevops 6.7.0. ci-supply-chain builds containerd 2.4.2. pytest is hash-locked. semgrep still requires mcp 1.29.0.
- 2026-11-15: reusable workflows the homelab callers use accept `runs_on` (JSON, default `"ubuntu-24.04"`). Signing moved to `common-release-sign.yml` so `common-release.yml` requests `contents: write` only. Still not tagged. The 2026-11-14 tofu, sops, and ansible inputs are in the same unreleased 6.5.0.
- 2026-11-14: common-tofu-verify and common-sops-verify accept container_username and container_token. common-sops-verify host_mode runs the ciphertext check without an image pull. Ciphertext must be AES256_GCM and must not contain a private key block. common-secrets-sast uploads redacted JSON. common-ansible-verify accepts playbooks and public_submodules. common-tofu-verify accepts test_directory. Not tagged yet.
- 2026-11-07: **6.0.1** runs the missing-pack check from the `scripts_ref` checkout. **6.0.0** turns doc-verify shfmt and markdownlint on by default. Guardrails 1.15.0, scaffold 1.12.0. semgrep stays on mcp 1.29.0. Image workflows still call containerdevops 6.3.5.
- 2026-11-01: **5.8.0** makes `common-release` `sign: true` run keyless `cosign sign-blob` and `actions/attest-build-provenance`. New `environment` input. No image republish. Do not move `5.7.0` or `5.6.2`.
- 2026-10-31: **5.7.0** adds `release_artifact` and `release_files` to `common-release`. No image republish. Do not move `5.6.2`.
- 2026-10-28: **5.6.1** published ci-lint, ci-supply-chain, and ci-iac with go-jose/v4 4.1.6. Tag **5.6.0** was not moved. **5.6.2** pins the linux/amd64 manifests in the reusable defaults, the rescan, and the Hub/GHCR pages. No second publish.
- 2026-10-28: Job containers log in to GHCR with `github.token`. Image scans use separate SARIF categories. Image workflows pin containerdevops 6.3.5. Lint callers grant `packages: read`. Scan callers grant `actions: read`.
- 2026-10-28: `common-doc-verify` no longer skips Dependabot. Callers pass `DEPENDABOT_GITHUB_TOKEN` on those pulls and `COMMONDEVOPS_READ_TOKEN` on Actions runs. grant, syft, grype, trivy, sops, tofu, and tflint Docker builds request go-jose/v4 4.1.6. tflint v0.65.0 is rebuilt from `502b6a38`. No tag and no image republish, so the 5.5.0 rescan still scans the published binaries.
- 2026-10-28: The 5.5.0 Debian posture SARIF for ci-lint and ci-supply-chain was uploaded to `refs/heads/main` at `2eac235`. Five of the 38 `trivy-posture-debian` alerts closed as fixed (138, 175, 176, 177, 257). The other 33 are still in the 5.5.0 ci-lint posture and stay open. Supply-chain adds 37 open alerts on the same commit. `trivy-ci-lint` and `trivy-ci-supply-chain` were last analyzed on 2026-10-26 at `4e6f3385` and did not close. Do not move `5.4.4`–`5.5.3`.
- 2026-10-28: **5.5.3** on `c8ab717` puts reusable defaults back on the 5.3.3 digests. ci-lint and ci-supply-chain 5.5.0 are private, so other repos stay on commondevops `4a7c8c43`. Do not move `5.4.4`–`5.5.3`.
- 2026-10-28: **5.5.0** on `66f9b4a` published the images. **5.5.1** pins the linux/amd64 digests. Do not move `5.4.4`–`5.5.0`.
- 2026-10-27: pull request 234 is the 5.5.0 image refresh (trivy 0.76.1, grype 0.121.0, grant without a forced containerd). The Debian supply-chain build failed once on a proxy stream error. Do not tag 5.5.0 until that build is green. Do not move `5.4.4`–`5.4.8`.
- 2026-10-24: **5.4.8** on `32075ce` (PR 231) sets bash shells and an optional git mount. PR 232 merged as `0932c7bf` and adds `GITHUB_PATH` plus `PIP_BREAK_SYSTEM_PACKAGES`. No tag on `0932c7bf`. No GitHub Release after 5.4.4, so the images were not republished. Do not move `5.4.4`–`5.4.8`.
- 2026-10-23: Dismissed Scorecard Token-Permissions alerts 318, 312, and 314 under CI-042. Each token's only write scope is `security-events: write` for the dedicated SARIF upload job. Review 2026-12-31. Scan jobs that upload SARIF themselves stay open.
- 2026-10-23: **5.4.3** — guardrails 1.13.1. CMN-PRIV-001 job-container credentials. Hub Overview push when `docs/docker-hub*.md` changes. Tag only. No GitHub Release.
- 2026-10-23: Hub Overview dispatch for `ci-lint`, `ci-supply-chain`, and `ci-iac`. It does not republish images.
- 2026-10-23: **5.4.2** — record the `ci-iac` digest from the 5.4.1 release publish (`sha256:3a25e6c3…`). Tag only, so the image workflow does not publish again.
- 2026-10-23: **5.4.1** — image callers pin containerdevops **6.3.0**. The release publish moved `ci-iac` `latest`.
- 2026-10-23: **5.4.0** — `ci-iac` (OpenTofu, tflint, sops, age, ansible-lint), `common-tofu-verify`, `common-sops-verify`, `common-pins-verify`, `common-threshold-drift`. Vendored `license_deny_list` matches guardrails 1.12.0.
- 2026-10-02: Rebuild actionlint and grant on DHI Go 1.26.8; hashed ci-lint
  lock; retire SC-PROV-001; `common-token-audit.yml`. Images not republished
  until the next GitHub Release.
- 2026-10-02: tool lock is semgrep **1.179.0**, PyJWT **2.15.1**, mcp 1.29.0,
  urllib3 2.8.0. ci-lint Dockerfiles install those pins directly; the PyJWT
  override file is gone (CMN-CVE-001-T3). Images are not republished yet.
- 2026-10-01: **5.2.6** (tag-only) — containerdevops **6.1.0**
  (`edef9c84…`). The tool lock was semgrep 1.178.0, mcp 1.29.0, urllib3 2.8.0.
  The sweep deletes pull and tag Actions caches. Images are not republished.
- 2026-10-01: **5.2.5** (tag-only) — write 5.2.4 alpine/debian digests.
  Debian OpenSSL is `deb13u3` in that publish. No GitHub Release.
- 2026-10-01: **5.2.4** — DHI syft 1.52.0, grype 0.119.0, trivy 0.74.0, and
  gitleaks (still 8.30.1, rebuilt, binary now at `/usr/bin/gitleaks`) drop
  fixable HIGH findings. grant 0.6.8 and actionlint 1.7.12 stay. Debian
  Python base now ships OpenSSL `deb13u3`. Image digests are written
  back after the GitHub Release publishes.
- 2026-09-30: guardrails **1.8.0** / scaffold **1.7.0**. Methodology decision
  links cite **1.6.0** (no methodologies submodule). Synced scaffold templates.
- 2026-09-15: **5.1.2** (tag-only) — write 5.1.1 alpine/debian Hub digests
  (`ci-lint` `35a82a43…` / `6834b695…`, `ci-supply-chain` `10c82137…` /
  `ad653b38…`). Hub `latest` == `5.1.1` alpine.
- 2026-09-15: **5.1.1** — containerdevops 5.0.2 nested pin, scheduled rescans
  off `ci-lint:4.0.0` / `ci-supply-chain:3.0.0` onto 5.1.0 Hub digests,
  Hub/Packages target 5.1.1. Hub `latest` == `latest-alpine` (flavor fix);
  monthly rebuild on the 15th moved `latest` off the 5.1.0 SemVer tag — pin
  digests. GHCR pulls 403 without `read:packages`; Hub digests used for
  writeback.
- 2026-09-15: Quota sweep — leftover `container-image-*` artifacts deleted.
  GHA cache remains `mode=min` via containerdevops (no GHCR published-tag delete).
- 2026-09-14: **5.1.0** — re-pin containerdevops 5.0.1 GHCR handoff, CHANGELOG,
  SC-SIGN/SC-PROV, zizmor config parity, Alpine secrets scan, threshold-driven
  supply-chain severity.
- 2026-09-14: Tagged **5.0.0** + GitHub Release (`bcddb5db…`, #88).
- 2026-09-14: CMN-PIN-001 / CMN-WF-004 / CMN-RESCAN-001 — guardrails `1.6.0` +
  scaffold `1.5.0`; containerdevops `4.0.0` + `size_class: ci_toolchain`;
  fail-closed threshold reader; collect-then-fail; digest-pinned rescans;
  POSIX `scripts_ref` recipe; REL-CHG-001 deviation.
- 2026-09-11: Filed CMN-WF-004 (promote POSIX `check-ci-docker.sh` via `scripts_ref`)
  and CMN-RESCAN-001 (`container-published-rescan` caller recipe). Tag `4.1.0` is
  current. Doc-repo `common-doc-verify` adoption is blocked on `COMMONDEVOPS_READ_TOKEN`.
- 2026-09-11: CMN-WF-003 POSIX `check-ci-docker.sh` + shared `scripts/ci-steps.sh`;
  CMN-DOC-001 permission matrix and `ghcr-package-visibility` link; filed
  CMN-PIN-001 (stale non-tag guardrails pin vs 1.6.0). Digest-pinned default
  `COMMONDEVOPS_CI_IMAGE`.
- 2026-09-11: Wave 4 — `devops-security.yml` published rescans call
  `container-published-rescan.yml@3.0.2` (`3607bf0…`) with unique artifacts.
  Image CI stays on `container-scan.yml` at the same SHA.
- 2026-09-11: Wave 4 — add reusable `common-doc-verify.yml` (shellcheck/ruff/YAML/link
  lint) and `common-scaffold-verify.yml` (issues-sync `--validate-only` + SCAFFOLD_REF).
  Doc-repo callers and `GUARDRAILS_READ_TOKEN` wiring are follow-up. Do not treat
  older consumer pins (`74695e8`, `4fd8392`, `e4e902e`) as having these files.
- 2026-09-11: accepted copilot ai-reviewer findings filed as CMN-WF-003 and
  CMN-DOC-001 on `feature-rescan-permissions-trivyignore` (not committed; do
  not run live `issues-sync.py` until approved).
- 2026-09-11: `packages: read` on published-image rescans and ci-lint /
  ci-supply-chain scan jobs; zizmor `self-repository` ignored until actionlint
  supports `uses: $/…`; DHI python 3.13 donor digests refreshed (DOCKER-BUILD-006);
  Trivy ignore extended for Go stdlib / x/crypto in donor binaries.
- 2026-08-12: containerdevops `3.0.0` published Alpine `ci-container` on ci-lint
  `4.0.0`; reusable callers **remain** on containerdevops `2.4.0` (no reusable delta).
- 2026-08-12: CMN-IMG-003 / release `4.0.0` — Alpine `ci-lint` owns unsuffixed,
  static Debian shellcheck/gitleaks donors, unify `CMD ["sh"]` (fixes broken Alpine
  `ci-supply-chain` default command), pins → containerdevops `2.4.0`.
- 2026-08-12: #54 bump guardrails past ci-base drop (`5a7ac83…`).
- 2026-08-12: CMN-IMG-001 / CMN-IMG-002 / release `3.0.0` — delete `docker/ci-base`,
  add Alpine `ci-supply-chain` (`-alpine`/`-debian`; Alpine owns unsuffixed),
  re-pin containerdevops `2.3.0`.
- 2026-08-12: CMN-WF-001 / CMN-WF-002 / CMN-SC-001 — per-image ignorefiles,
  posture `ignorefile: none`, `release_token`, real registry rescan, install
  SHA256 + actionlint tarball, pin containerdevops `2.2.0`, tighten
  continuous-improvement evidence rule.
- 2026-08-12: Dependabot `all-dependencies` (scorecard-action 2.4.4, codeql upload-sarif).
- 2026-08-12: wire Dependabot `registries:` for private git + dhi.io.
- 2026-08-12: CMN-012 — re-pin containerdevops, image metadata, Hub/GHCR docs;
  releases `2.0.2` (prefer over `2.0.1`).
- 2026-08-11: split ci-base → ci-lint + ci-supply-chain; release `2.0.0`.

*Last updated: 2027-01-02 — v6.36.0 prepared on `feature-wave22`; the first GitHub run must show GUARDRAILS_READ_TOKEN reading github-scaffold. No deviation is open.*
