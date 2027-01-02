# syntax=docker/dockerfile:1
# Org CI lint image — workflow linters + secrets/SAST CLIs for commondevops.
# Refresh digests: docker login dhi.io && bash scripts/pin-dhi-digests.sh docker/ci-lint/Dockerfile
#
# Binary path discoveries (2026-08-10):
#   dhi.io/shellcheck:0-debian13 → /usr/local/bin/shellcheck
#   gitleaks v8.30.1 is rebuilt in-image on Go 1.27.5 (commit 83d9cd68)
#   hadolint/hadolint:v2.17.0-alpine → /bin/hadolint
#   actionlint v1.7.12 is rebuilt in-image on Go 1.27.5 (commit 914e7df2)
#   ghcr.io/astral-sh/uv:0.14.0  → /uv (build stage only)
#
# No HEALTHCHECK: short-lived CI toolchain (CLI job container), not a supervised
# service (DOCKER-RUN-002 / DOCKER-RUN-006).

# actionlint v1.7.12 rebuilt with Go 1.27.5. Stdlib fixes only; modules stay
# at the upstream go.sum (CMN-CVE-001).
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS actionlint-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/rhysd/actionlint.git \
 && git fetch --depth 1 origin 914e7df21a07ef503a81201c76d2b11c789d3fca \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "914e7df21a07ef503a81201c76d2b11c789d3fca" \
 && CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/actionlint ./cmd/actionlint

# gitleaks v8.30.1 rebuilt with Go 1.27.5 and brotli 1.3.0 (GO-2026-6888).
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS gitleaks-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/gitleaks/gitleaks.git \
 && git fetch --depth 1 origin tag v8.30.1 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "83d9cd684c87d95d656c1458ef04895a7f1cbd8e" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.62.0 golang.org/x/text@v0.45.0 github.com/klauspost/compress@v1.21.0 github.com/andybalholm/brotli@v1.3.0 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w -X github.com/zricethezav/gitleaks/v8/version.Version=v8.30.1" -o /out/gitleaks . \
 && test -z "$(git status --porcelain)"

# ---------------------------------------------------------------------------
# pybuild — install Python CLIs; uv stays out of the final image (~53 MB).
# ---------------------------------------------------------------------------
FROM dhi.io/python:3.13-debian13-dev@sha256:a2837817159712909e14bdbdaa6410dfca6e595a70a8b761751d95b491854b22 AS pybuild
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f \
  /uv /usr/local/bin/uv
ENV UV_SYSTEM_PYTHON=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# uv.lock has the versions and hashes (pyproject.toml). The export installs them into
# the system Python. --no-deps: the lock is complete, and pip would enforce the pins
# that it overrides.
COPY pyproject.toml uv.lock /lock/
RUN uv export --quiet --frozen --project /lock --only-group debian --no-emit-project --output-file /tmp/requirements.txt \
 && uv pip install --system --no-cache --no-deps --require-hashes -r /tmp/requirements.txt \
 && rm -rf /tmp/requirements.txt /lock

# gzip donor. The install stays out of the final image so dive does not count
# the apt indexes. actions/checkout runs tar, and tar execs this binary.
FROM dhi.io/python:3.13-debian13-dev@sha256:a2837817159712909e14bdbdaa6410dfca6e595a70a8b761751d95b491854b22 AS gzip-donor
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends gzip=1.13-1+deb13u1+dhi2 \
 && rm -rf /var/lib/apt/lists/*
USER 1000

# ---------------------------------------------------------------------------
# Final image
# ---------------------------------------------------------------------------
FROM dhi.io/python:3.13-debian13-dev@sha256:a2837817159712909e14bdbdaa6410dfca6e595a70a8b761751d95b491854b22

LABEL org.opencontainers.image.title="ci-lint" \
      org.opencontainers.image.description="Short-lived CI toolchain image for lint and secrets/SAST: actionlint, hadolint, shellcheck, zizmor, yamllint, gitleaks, semgrep. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/commondevops" \
      org.opencontainers.image.url="https://hub.docker.com/r/pirlruc/ci-lint" \
      org.opencontainers.image.documentation="https://hub.docker.com/r/pirlruc/ci-lint" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="Apache-2.0"

COPY --from=dhi.io/shellcheck:0-debian13@sha256:034bc670936e6ac4a55940614c0f7161d96fce3e9d1f449d2c7e4d75cd620d25 \
  /usr/local/bin/shellcheck /usr/local/bin/shellcheck
COPY --from=gitleaks-build /out/gitleaks /usr/local/bin/gitleaks
COPY --from=hadolint/hadolint:v2.17.0-alpine@sha256:4bddb3dfc0f5183dfd32ddd0d63b4371a472b1845dd967aef63bc2cd7a89a480 \
  /bin/hadolint /usr/local/bin/hadolint
COPY --from=actionlint-build /out/actionlint /usr/local/bin/actionlint
COPY --from=gzip-donor /usr/bin/gzip /usr/bin/gzip

# Python packages + console scripts from pybuild (no uv binary in final).
COPY --from=pybuild /usr/lib/python3.13/site-packages /usr/lib/python3.13/site-packages
COPY --from=pybuild /usr/bin/semgrep /usr/bin/pysemgrep /usr/bin/zizmor /usr/bin/yamllint /usr/bin/

ENV PATH="/usr/local/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Drop build-only headers/dev packages and the DHI status.d stubs that apt-get
# purge leaves behind (Trivy otherwise reports phantom linux-libc-dev CVEs).
# The DHI base ships OpenSSL 3.5.10 (CVE-2026-107494, CVE-2026-124709). The
# build fails on an older base (DOCKER-BUILD-006).
USER root
RUN set -eu; \
    for p in linux-libc-dev libc6-dev libexpat1-dev libpython-3.13-dev \
             python-3.13-dev zlib1g-dev rpcsvc-proto; do \
      if dpkg-query -W "$p" >/dev/null 2>&1; then \
        apt-get purge -y --auto-remove "$p"; \
      fi; \
      rm -f "/var/lib/dpkg/status.d/${p}" "/var/lib/dpkg/status.d/${p}.md5sums"; \
    done; \
    for p in libssl3t64 openssl openssl-provider-legacy; do \
      v="$(dpkg-query -W -f '${Version}' "$p")"; \
      dpkg --compare-versions "$v" ge 3.5.10-1~deb13u1 || exit 1; \
    done; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/*

WORKDIR /workspace

# Non-root default user. DHI images have no useradd; write passwd/group directly.
# Login shell is /bin/sh so the same CMD works on Debian and Alpine variants.
RUN printf 'ci:x:1000:1000::/home/ci:/bin/sh\n' >> /etc/passwd \
 && printf 'ci:x:1000:\n' >> /etc/group \
 && mkdir -p /home/ci \
 && chown -R 1000:1000 /home/ci /workspace
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +
USER 1000:1000

ENTRYPOINT []
CMD ["sh"]
