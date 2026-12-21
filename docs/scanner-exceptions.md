# Scanner exceptions

There are none. Every scan runs without an ignore entry, and
`docs/guardrail-deviations.yml` holds no open deviation. The files at
`docker/*/.trivyignore.yaml` record the last scan and are empty on purpose.

## semgrep overrides (CMN-MCP-001)

semgrep 1.189.0 pins `mcp==1.29.0` and `wcmatch~=8.3`. mcp 1.29.0 has
CVE-2026-115563, and wcmatch 8.x has an open advisory. No semgrep release
accepts the fixed versions, so `scripts/ci-overrides.txt` overrides both pins.

Evidence of 2026-12-21, semgrep 1.189.0 with the pinned and with the overridden
versions:

| Check | Result |
| --- | --- |
| Findings, scanned files, skipped files, and errors on six repositories (about 1,500 files) | Identical |
| The same on a fixture with a finding and ignored paths | Identical |
| 6,000 generated glob patterns against 120 paths in wcmatch 8.x and 11.2 | Identical |

semgrep uses mcp only for `semgrep mcp`, which no workflow runs.

Rules for the two locks:

- Generate them with the command in their header. It names the override file.
- Install them with `--no-deps`. pip enforces the semgrep pins otherwise.
- Repeat the comparison when semgrep, mcp, or wcmatch changes version. Remove an
  override as soon as semgrep allows the fixed version.
- Dependabot does not read the override file. If it proposes `mcp==1.29.0`,
  the image and repository scans fail, so close that change.

## Two locks for the same tools

`scripts/requirements.txt` and `docker/ci-lint/requirements.txt` both pin
semgrep, zizmor, and PyYAML. They stay separate:

- `common-secrets-sast`, `common-infra-lint`, and `common-doc-verify` install
  `scripts/requirements.txt` inside the job container on every run. A caller
  that sets `container_image` to a public image other than ci-lint still gets
  hash-locked tools.
- The ci-lint image lock adds the image-only tools and an explicit PyJWT pin,
  and is rebuilt only when `docker/ci-lint/` changes.

Bump both locks in the same pull request so the pins never diverge.
