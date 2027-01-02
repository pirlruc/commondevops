# ci-iac (GitHub Packages)

`ghcr.io/pirlruc/ci-iac` is the Debian CI image for OpenTofu, tflint, sops,
age, and ansible-lint. The same digest is published to Docker Hub as
`pirlruc/ci-iac`. The Hub overview is
<https://github.com/pirlruc/commondevops/blob/main/docs/docker-hub-ci-iac.md>.

Pull with a token that has `read:packages` on this private package:

```bash
docker pull ghcr.io/pirlruc/ci-iac:6.36.0
```

Pin the digest. `latest` moves on the monthly rebuild.

```bash
docker pull ghcr.io/pirlruc/ci-iac@sha256:dd02dbc2b4bebbc0136bfd63acac43c932a7f36aa725bb26606a1ed131472251
```

The package is private. Actions jobs that use it need `packages: read`, and
the package's Actions access list must include the caller repository.
Pin the linux/amd64 manifest, not the index, in `container.image`:

```yaml
container:
  image: ghcr.io/pirlruc/ci-iac@sha256:dd02dbc2b4bebbc0136bfd63acac43c932a7f36aa725bb26606a1ed131472251
  credentials:
    username: ${{ github.actor }}
    password: ${{ github.token }}
```

Local check:

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace \
  ghcr.io/pirlruc/ci-iac:5.6.1 \
  tofu version
```

Visibility is set in the GitHub UI. The steps are in
<https://github.com/pirlruc/commondevops/blob/main/.github/workflows/ghcr-package-visibility.yml>.

## License

Apache License 2.0 for the files of this repository: see
<https://github.com/pirlruc/commondevops/blob/main/LICENSE> and
<https://github.com/pirlruc/commondevops/blob/main/NOTICE>. Each tool in the
image keeps its own licence.
