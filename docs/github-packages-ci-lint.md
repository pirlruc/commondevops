# ci-lint (GitHub Packages)

Short-lived CI toolchain image for GitHub Actions jobs that run workflow lint
and secrets/SAST: actionlint, hadolint, shellcheck, zizmor, yamllint, gitleaks,
and semgrep. Not a product runtime — no `HEALTHCHECK`.

## Image

| Item | Value |
|------|--------|
| GHCR | `ghcr.io/pirlruc/ci-lint` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |

### Tags

| Tag | Meaning |
|-----|---------|
| `6.36.0` / `6.36.0-debian` / `latest` / `latest-debian` | Debian index `sha256:43af004199ff9bb9f6bb80a525855b7896aaf14bdc9ec683c3888accfb9cbb6d`, linux/amd64 `sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4` |
| `6.36.0-alpine` / `latest-alpine` | Alpine index `sha256:1d73943bdde2b29e76f5151a8864bf1548e05cfdeb3997aadb3670aa629fe6ad`, linux/amd64 `sha256:5c3cfa43e546d8b810bb6b0da7796c982cb4773ffbc9c7b7c548cc61990c3283` |
| `6.10.1` / `6.10.1-debian` | Previous Debian index `sha256:fe8451208cea28fc7cd2953d289a39620379e9e762ca8e50563de2c53a0ec9b5`, linux/amd64 `sha256:9e3fa55713747600a8088912d9fd92366eeaf63e01902c9de3d550a0edde58a6` |
| `6.10.1-alpine` | Previous Alpine index `sha256:a308e264ec008c21018fc4e37434dd50f6ebcc0f744eabfae2051763ab8ed1be`, linux/amd64 `sha256:583bc61a4b9a02d9ab55f4c33f3f8d8c4e22f36426c738d15d2e2d249f96659c` |
| `5.6.1` / `5.6.1-debian` | Previous Debian index `sha256:8f1c48449167ba92fd2f922a249e65fcc9e58fc81582430cf7ce2d0c49aa24fa` |
| `5.6.1-alpine` | Previous Alpine index `sha256:a9aac8fa6dd5c9d8c2ab6c0b4f50a58fe42d0b50c13ebf284ef226462dbb79ab` |
| `5.5.0` / `5.5.0-debian` | Debian index `sha256:5551873fd68cc807611f3feddfdca79c5f73dc8cab87031c8e548cae29e6661a` |
| `5.5.0-alpine` | Alpine index `sha256:8234f7bf2f905dec59e7a63625a8ad58d8105e2b33e09d704757d2a1ef0af842` |
| `5.3.3` / `5.3.3-debian` | Previous Debian `sha256:86283d1f23d30452dfef2a6032917668db7a42040a33156834ae4b75d9909a3b` |
| `5.3.3-alpine` | Previous Alpine `sha256:bdd9c2ea12ad700da6ebd8426845d883510156a188b741f32ffd9ceb3f43f830` |
| `5.3.0` / `5.3.0-debian` | Previous Debian `sha256:38b9afe1086295b011e69d092cf06ee133c17b9784e82a19826db7432ae35c45` |
| `5.3.0-alpine` | Previous Alpine `sha256:c55c8f74f2d99d7725cd5a2f785a3782b37d92939baa482a6774308cc5846bf9` |
| `5.2.4` / `5.2.4-alpine` | Previous Alpine `sha256:e0a51c64b004c6f4e4ca1672f3bb865aaf03d91bd8a2e228e0fa39be1174dfb4` |
| `5.2.4-debian` | Previous Debian `sha256:618b469a95b60097eb709830cbe3ee079a78f614ad0bf74b5643d4c8c0895cec` |
| `5.2.2` / `5.2.2-alpine` | Previous Alpine `sha256:fd24e836c677e044163aab19e1e7d49d92ce34576deb7970b1ae16ea52b36d1b` |
| `5.2.2-debian` | Previous Debian `sha256:2cb20ba2d39f55ccc4195acc162013162682cb3bcccc31c300261965ca9b30c1` |
| `5.1.0` / `5.1.0-alpine` | Previous Alpine `sha256:fc7d91c3ad2ca946e50395227b86396ac92d90afa14e9ca8c301909a5424085c` |
| `5.1.0-debian` | Previous Debian `sha256:c46d04b224d6a7e3227c02aa693c6cce277614be9432f6a6bcc88e8dbbbe1a7d` |
| `latest` / `latest-debian` | Latest non-prerelease Debian publish |
| `latest-alpine` | Latest non-prerelease Alpine publish |
| `sha-<git>` / `sha-<git>-alpine` / `sha-<git>-debian` | Exact git SHA of the published commit |

From 5.3.0, Debian owns unsuffixed tags and `latest`. semgrep has
no musllinux wheel, so the Alpine variant does not include semgrep. Prefer an
explicit `-alpine` / `-debian` suffix when the libc matters; prefer a digest
in production. A monthly rebuild may move `latest` off the SemVer tag — pin
the digest, not `latest`.

## Authentication

If the package is public, anonymous pulls work:

```bash
docker pull ghcr.io/pirlruc/ci-lint:6.36.0
```

If the package is private, authenticate with a PAT that has `read:packages`:

```bash
echo "$CR_PAT" | docker login ghcr.io -u USERNAME --password-stdin
docker pull ghcr.io/pirlruc/ci-lint:6.36.0
# or
docker pull ghcr.io/pirlruc/ci-lint@sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4
```

## Use as a GitHub Actions job container

```yaml
jobs:
  lint:
    runs-on: ubuntu-24.04
    container:
      image: ghcr.io/pirlruc/ci-lint@sha256:f9001c4c8726f72107545094237d4fc0592baca023cfa299a532634666d88111
      credentials:
        username: ${{ github.actor }}
        password: ${{ secrets.GITHUB_TOKEN }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - run: actionlint .github/workflows/*.yml
```

Grant the package **Actions** Read access for the calling repository when using
`GITHUB_TOKEN`, or pass a PAT with `read:packages`.

## Quick start (local)

```bash
docker run --rm -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-lint:6.36.0 \
  actionlint .github/workflows/*.yml
```

Hardened local run:

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-lint:6.36.0 \
  semgrep scan --config auto --error .
```

## What is inside

| Tool | Role |
|------|------|
| actionlint | GitHub Actions workflow lint |
| hadolint | Dockerfile lint |
| shellcheck | Shell script lint |
| zizmor | Actions security lint |
| yamllint | YAML lint |
| gitleaks | Secrets detection |
| semgrep | SAST (`--config auto`) |

Not included: syft, grype, trivy, grant, cosign, dive (see `ci-supply-chain`
and `ci-container`).

## Verify a publish

```bash
docker pull ghcr.io/pirlruc/ci-lint@sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4

cosign verify \
  --certificate-identity-regexp '^https://github.com/pirlruc/containerdevops/\.github/workflows/container-publish\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/pirlruc/ci-lint@sha256:d6d41226bf672c4aedc7409378375d4e48d2de0f7d67daccd8a94b295753e7f4
```

Signing runs only when the source repository is public.

## Vulnerabilities

Donor Go binaries (notably actionlint) embed stdlib CVEs that only clear when
upstream publishes a newer digest. The publish gate uses `--pkg-types library`.
shellcheck and gitleaks on the Alpine variant are copied from the Debian DHI
donors (no Alpine DHI build exists; both binaries are statically linked).

## License

Apache License 2.0 for the files of this repository: see
<https://github.com/pirlruc/commondevops/blob/main/LICENSE> and
<https://github.com/pirlruc/commondevops/blob/main/NOTICE>. Each tool in the
image keeps its own licence.
