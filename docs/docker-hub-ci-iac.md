# ci-iac

Short-lived CI image for OpenTofu, tflint, sops, age, and ansible-lint.
It is not a product runtime and has no `HEALTHCHECK`. Workflow lint and
secrets scanning stay on `ci-lint`.

## Image

| Item | Value |
|------|--------|
| Docker Hub | `pirlruc/ci-iac` |
| GHCR | `ghcr.io/pirlruc/ci-iac` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |

### Tags

| Tag | Meaning |
|-----|---------|
| `6.36.0` / `latest` | Debian index `sha256:da31ab45e46f54c248ec1707aa0cfc8c609b67ec3e1aa47e42e3921d8630c091`, linux/amd64 `sha256:dd02dbc2b4bebbc0136bfd63acac43c932a7f36aa725bb26606a1ed131472251` |
| `6.10.1` | Previous Debian index `sha256:5f5bbed1cd03e6b8e219fe79d16f3571aebf3959157faefba46c6c0d4199535e`, linux/amd64 `sha256:828cbe098f1f90347a2702ad08dc21aa7d47e60e31084dcc290ece80e660f636` |
| `5.6.1` | Previous Debian index `sha256:a34500c4c4d873e77763e6a90ca255beca504018c323366b6b2047c47a42a5a4` |
| `5.5.0` | Debian index `sha256:b4ca9d6c75c4e7c0b6905f0125dd69910d2a92996f27dd2442dd815e4feaac5f` |
| `5.4.1` | Previous Debian `sha256:3a25e6c307ebe0e06466e3026b7ed91b1c5a7b24d45382eb986c578fa4cd0a03` |
| `5.4.0` | Previous Debian `sha256:c3a4d978d820027737a388357a778d99075625667a838b20567747012f6205c0` |
| `sha-<git>` | Git commit of the published image |

Pin the digest. A monthly rebuild can move `latest`.

```bash
docker pull pirlruc/ci-iac@sha256:dd02dbc2b4bebbc0136bfd63acac43c932a7f36aa725bb26606a1ed131472251
```

## Tools

| Tool | Version |
|------|---------|
| OpenTofu | 1.13.14, rebuilt with Go 1.27.5 |
| tflint | 0.66.0 |
| sops | 3.13.3, rebuilt with Go 1.27.5 |
| age | 1.4.0, rebuilt with Go 1.27.5 |
| ansible-lint | 26.11.1 |

## Quick start

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp \
  pirlruc/ci-iac:5.6.1 \
  tofu fmt -check -recursive
```

The Age private key does not belong in this image or in CI. `sops` here
checks that a file is encrypted. It does not decrypt.

Source: <https://github.com/pirlruc/commondevops>

## License

Apache License 2.0 for the files of this repository: see
<https://github.com/pirlruc/commondevops/blob/main/LICENSE> and
<https://github.com/pirlruc/commondevops/blob/main/NOTICE>. Each tool in the
image keeps its own licence.
