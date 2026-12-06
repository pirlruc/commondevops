# Scanner exceptions

Dependabot alerts that stay open because the pinned tool has no release that
clears them. Review each row on or before its date.

| Package | Pin | Why | Review |
| --- | --- | --- | --- |
| mcp | 1.29.0 | semgrep 1.185.0 requires `mcp==1.29.0`. No newer semgrep release accepts `mcp>=1.30.0`. | 2027-02-13 |
| opentelemetry-api | 1.37.0 | semgrep 1.185.0 requires `opentelemetry-api~=1.37.0`. | 2027-02-13 |

The alerts are in `docker/ci-lint/requirements.txt` and `scripts/requirements.txt`.
SC-TRIAGE-001 covers donor binaries. This row is the same idea for a Python
tool whose own lock forbids the fix.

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
