# ci-supply-chain (GitHub Packages)

Short-lived CI toolchain image for GitHub Actions jobs that generate SBOMs and
run vulnerability / license gates: syft, grype, trivy, and grant. Not a product
runtime — no `HEALTHCHECK`.

## Image

| Item | Value |
|------|--------|
| GHCR | `ghcr.io/pirlruc/ci-supply-chain` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |

### Tags

| Tag | Meaning |
|-----|---------|
| `6.36.0` / `6.36.0-alpine` / `latest` / `latest-alpine` | Alpine index `sha256:36e29e9fa39c60c7987d610e791947590f79bde8b78ff53349e56ef03a247836`, linux/amd64 `sha256:78f7818e77c224d4da6a993ca649d72763e8e033186e7e776bd376bac42072ff` |
| `6.36.0-debian` / `latest-debian` | Debian index `sha256:33aa9925e9cfa12d94efab3d6ebf641dcb2cb5ac86f537c711c81fb9f8bf0f81`, linux/amd64 `sha256:836652a9c09f03b20b52b5d0f341da2c58ae77ebc9169ad23d3208b56d81369f` |
| `6.10.1` / `6.10.1-alpine` | Previous Alpine index `sha256:5c828d2345c1d81d884edc060c7e67859793b0767a3cb20bbd47889c4fbad7ff`, linux/amd64 `sha256:3cd91af0e57827678edbe04d967eb515dde12f9dc532f990829b320f5db07261` |
| `6.10.1-debian` / `latest-debian` | Debian index `sha256:6e88a5697e8a9663910e22a63d873279947f388b0d968307570362e476bafe7e`, linux/amd64 `sha256:4201515dd229bba26a4b275370f47f4c6ae7df52778408b0277336ee38c810ef` |
| `6.8.0` / `6.8.0-alpine` | Previous Alpine index `sha256:dde94df82c06621a1f4616fbee584f93ad2fd178a3ab90e1ae241fe65e61d7cc`, linux/amd64 `sha256:07518afbf12aa3e2aeeb1e220e2dcb3a633e2d8c1583a60612f30855970a1008` |
| `6.8.0-debian` | Previous Debian index `sha256:7e735970b8f048101e6ff7a02bf507ca930f87b69786a7178d2ec6820f9fb01f`, linux/amd64 `sha256:cceea28e7719138294d11396fa3b9ebdb078d5997de6b4454b9e3f14e33d5133` |
| `5.6.1` / `5.6.1-alpine` | Previous Alpine index `sha256:e922f8f384919c8c242a6e71bd81b16cfa2b0debdff759b312cb774b4bc4121a` |
| `5.6.1-debian` | Previous Debian index `sha256:c08f61772815421d43c050de0591f85919a701f97269e33a6d2dcb22a493bf90` |
| `5.5.0` / `5.5.0-alpine` | Alpine index `sha256:5e5485a8634cbfb0f7cc48eae61145b871f2a897439d4199c9229887a86f414e` |
| `5.5.0-debian` | Debian index `sha256:690fc19c4b533022e24ecbbb553e3ad52e027ad419523b1e904234313d8baaeb` |
| `5.3.3` / `5.3.3-alpine` | Previous Alpine `sha256:eaa177b7c527ebe54449bb77b39dfd3eb9e7f403c799044a1b6647677a0aba74` |
| `5.3.3-debian` | Previous Debian `sha256:c4319ff77a65c1223f214ca27c545a1bc81da023ea0ee33a697fc817c54c2099` |
| `5.3.0` / `5.3.0-alpine` | Previous Alpine `sha256:71ad1ca2f404147d00351b492d051c1213dacffeb961fcd96f2053e7715ab17e` |
| `5.3.0-debian` | Previous Debian `sha256:6706b44d46e252537af3ad77b797c6c880f98afa2059e954cbf0d597ff054900` |
| `5.2.4` / `5.2.4-alpine` | Previous Alpine `sha256:f7abb77fd31aeb68bf31ff391ed0e54825f706314607dc1570088e19d3d6c55c` |
| `5.2.4-debian` | Previous Debian `sha256:99aa0689b82930919e525e2f6afdbfde5819bb1ab587e2fd2be20022a0f204fc` |
| `5.2.2` / `5.2.2-alpine` | Previous Alpine `sha256:2ea8da1b95fd393e8b2897fb0d11eba97d9036d9df011519bed058df172a9257` |
| `5.2.2-debian` | Previous Debian `sha256:8c8235b4c116be68915c08c5518b8e9f26d4b60fd8ed8b70a9653afcc2999623` |
| `5.1.0` / `5.1.0-alpine` | Previous Alpine `sha256:1bbe1ff600e0b1b9bb05e5f3acd512776bf65d48728a883dc074e6d52af10b07` |
| `5.1.0-debian` | Previous Debian `sha256:b2827c388dccbfdd60538d33bfe58df1fda356bfb39de31076291b67414c5d31` |
| `latest` / `latest-alpine` | Latest non-prerelease Alpine publish |
| `latest-debian` | Latest non-prerelease Debian publish |
| `sha-<git>` / `sha-<git>-alpine` / `sha-<git>-debian` | Exact git SHA of the published commit |

Alpine owns the unsuffixed tags because it currently has the lower OS vulnerability
posture on the DHI catalog. Prefer an explicit `-alpine` / `-debian` suffix when the
libc matters; prefer a digest in production.
`latest` equals `latest-alpine` (`flavor: latest=false`). A monthly rebuild may
move `latest` off the SemVer tag — pin the digest, not `latest`.

## Authentication

If the package is public, anonymous pulls work:

```bash
docker pull ghcr.io/pirlruc/ci-supply-chain:6.36.0
```

If the package is private, authenticate with a PAT that has `read:packages`:

```bash
echo "$CR_PAT" | docker login ghcr.io -u USERNAME --password-stdin
docker pull ghcr.io/pirlruc/ci-supply-chain:6.36.0
# or
docker pull ghcr.io/pirlruc/ci-supply-chain@sha256:836652a9c09f03b20b52b5d0f341da2c58ae77ebc9169ad23d3208b56d81369f
```

## Use as a GitHub Actions job container

```yaml
jobs:
  supply-chain:
    runs-on: ubuntu-24.04
    container:
      image: ghcr.io/pirlruc/ci-supply-chain@sha256:cceea28e7719138294d11396fa3b9ebdb078d5997de6b4454b9e3f14e33d5133
      credentials:
        username: ${{ github.actor }}
        password: ${{ secrets.GITHUB_TOKEN }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - run: syft . -o spdx-json
```

Grant the package **Actions** Read access for the calling repository when using
`GITHUB_TOKEN`, or pass a PAT with `read:packages`.

## Quick start (local)

```bash
docker run --rm -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-supply-chain:6.10.1 \
  syft . -o spdx-json
```

Hardened local run:

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-supply-chain:6.10.1 \
  trivy fs --scanners vuln --severity HIGH,CRITICAL .
```

## What is inside

| Tool | Role |
|------|------|
| syft | SBOM generation |
| grype | Vulnerability scan from SBOM / image |
| trivy | Filesystem and image vulnerability scan |
| grant | License policy gate |

Not included: actionlint, hadolint, shellcheck, zizmor, yamllint, gitleaks,
semgrep (see `ci-lint`), cosign (installed on the publish runner), dive (see
`ci-container`).

## Verify a publish

```bash
docker pull ghcr.io/pirlruc/ci-supply-chain@sha256:78f7818e77c224d4da6a993ca649d72763e8e033186e7e776bd376bac42072ff

cosign verify \
  --certificate-identity-regexp '^https://github.com/pirlruc/containerdevops/\.github/workflows/container-publish\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/pirlruc/ci-supply-chain@sha256:78f7818e77c224d4da6a993ca649d72763e8e033186e7e776bd376bac42072ff
```

Signing runs only when the source repository is public.

## Vulnerabilities

Donor Go binaries embed dependency CVEs that only clear when upstream publishes
a newer digest. The publish gate uses `--pkg-types library`.

## License

Apache License 2.0 for the files of this repository: see
<https://github.com/pirlruc/commondevops/blob/main/LICENSE> and
<https://github.com/pirlruc/commondevops/blob/main/NOTICE>. Each tool in the
image keeps its own licence.
