# Scanner exceptions

There are none. Every scan runs without an ignore entry, and
`docs/guardrail-deviations.yml` holds no open deviation. The files at
`docker/*/.trivyignore.yaml` record the last scan and are empty on purpose.

## semgrep overrides (CMN-MCP-001)

semgrep 1.190.0 pins `mcp==1.29.0` and `wcmatch~=8.3`. mcp 1.29.0 has
CVE-2026-115563, and wcmatch 8.x has an open advisory. No semgrep release
accepts the fixed versions, so both locks override the pins:
`scripts/ci-overrides.txt` for `scripts/requirements.txt`, and
`override-dependencies` in `docker/ci-lint/pyproject.toml` for the image.

Evidence of 2027-01-02, semgrep 1.190.0 with the pinned versions (mcp 1.29.0,
wcmatch 8.5.2) and with the overridden ones (mcp 1.30.0, wcmatch 13.0.2). Both
runs used the same saved `p/default` rules:

| Check | Result |
| --- | --- |
| Findings, scanned files, skipped files, and errors on six repositories (1,661 files) | Identical |
| The same on a fixture with seven findings, ignored paths, and a rule with `paths` | Identical |
| 6,000 generated rule paths against 120 paths, through the pattern handling of semgrep | Identical |

wcmatch alone differs: from 13.0, a pattern that ends in `**/` does not match a
path without a final slash. semgrep adds a second form with `**` after such a
pattern, so its result is the same. Test a new wcmatch through
`TargetManager.preprocess_path_patterns`, not with `globmatch` alone.

semgrep uses mcp only for `semgrep mcp`, which no workflow runs.

Rules for the two locks:

- Generate `scripts/requirements.txt` with the command in its header, and the
  image lock with `uv lock --project docker/ci-lint`.
- Install them with `--no-deps`. pip enforces the semgrep pins otherwise.
- Repeat the comparison when semgrep, mcp, or wcmatch changes version. Remove an
  override as soon as semgrep allows the fixed version.
- Dependabot does not read `scripts/ci-overrides.txt`. If it proposes
  `mcp==1.29.0`, the image and repository scans fail, so close that change.
- Change a version in both override lists in the same pull request.

## Two locks for the same tools

`scripts/requirements.txt` and `docker/ci-lint/uv.lock` both pin
semgrep, zizmor, and PyYAML. They stay separate:

- `common-secrets-sast`, `common-infra-lint`, and `common-doc-verify` install
  `scripts/requirements.txt` inside the job container on every run. A caller
  that sets `container_image` to a public image other than ci-lint still gets
  hash-locked tools.
- The ci-lint image lock adds the image-only tools and an explicit PyJWT pin,
  and is rebuilt only when `docker/ci-lint/` changes.

Bump both locks in the same pull request so the pins never diverge.
