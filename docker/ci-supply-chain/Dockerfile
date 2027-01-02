# syntax=docker/dockerfile:1
# Org CI supply-chain image — SBOM / vuln / license CLIs for commondevops.
# Refresh digests: docker login dhi.io && bash scripts/pin-dhi-digests.sh docker/ci-supply-chain/Dockerfile
#
# Binary path discoveries (2027-01-02):
#   syft 1.58.0, grype 0.124.0, and grant 0.8.1 are built from their tags.
#   github.com/blakesmith/ar has no patched release (GHSA-8r27-mm5g-38ww).
#   Each of those three stages replaces it with github.com/sbomify/ar
#   cac91ea00b05 via -modfile, so the worktree stays at the tag
#   (SC-TRIAGE-002). GONOSUMDB covers only that module path: the fork
#   reuses it, so the checksum database still holds the abandoned commit.
#   trivy 0.77.0 is fetched by tag. Overrides go through -modfile so the
#   binary records v0.77.0 instead of a dirty pseudo-version.
#   Proof, 2026-12-05: syft on debian:bookworm-slim
#   sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
#   listed the same 88 packages as syft 1.50.0. A library scan of this
#   image at HIGH,CRITICAL was empty, including GHSA-8r27-mm5g-38ww.
#
# cosign is intentionally omitted: container-publish installs it on the runner
# via INSTALL_ONLY when sign=true (~109 MB saved).
#
# No HEALTHCHECK: short-lived CI toolchain (CLI job container), not a supervised
# service (DOCKER-RUN-002 / DOCKER-RUN-006).

# grant v0.8.1 (1ba58419). The replace is the GHSA-8r27 fix.
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS grant-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/anchore/grant.git \
 && git fetch --depth 1 origin tag v0.8.1 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "1ba584191392815ac885d63495f995ad80a6e36c" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go mod edit -modfile=/tmp/go.mod -replace=github.com/blakesmith/ar=github.com/sbomify/ar@cac91ea00b05 \
 && GONOSUMDB=github.com/blakesmith/ar go get -modfile=/tmp/go.mod golang.org/x/net@v0.65.0 \
 && GONOSUMDB=github.com/blakesmith/ar go mod tidy -modfile=/tmp/go.mod \
 && GONOSUMDB=github.com/blakesmith/ar CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/grant ./cmd/grant \
 && test -z "$(git status --porcelain)"

# syft v1.58.0 (0849d9ac). The replace is the GHSA-8r27 fix.
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS syft-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/anchore/syft.git \
 && git fetch --depth 1 origin tag v1.58.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "0849d9ac0695f61ecbfa508ae7371db90d35ddea" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go mod edit -modfile=/tmp/go.mod -replace=github.com/blakesmith/ar=github.com/sbomify/ar@cac91ea00b05 \
 && GONOSUMDB=github.com/blakesmith/ar go get -modfile=/tmp/go.mod golang.org/x/net@v0.65.0 \
 && GONOSUMDB=github.com/blakesmith/ar go mod tidy -modfile=/tmp/go.mod \
 && GONOSUMDB=github.com/blakesmith/ar CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/syft ./cmd/syft \
 && test -z "$(git status --porcelain)"

# grype v0.124.0 (f28c6481). The replace is the GHSA-8r27 fix.
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS grype-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/anchore/grype.git \
 && git fetch --depth 1 origin tag v0.124.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "f28c64817b91de352e6ecc6e90303b644c627b70" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go mod edit -modfile=/tmp/go.mod -replace=github.com/blakesmith/ar=github.com/sbomify/ar@cac91ea00b05 \
 && GONOSUMDB=github.com/blakesmith/ar go get -modfile=/tmp/go.mod golang.org/x/net@v0.65.0 \
 && GONOSUMDB=github.com/blakesmith/ar go mod tidy -modfile=/tmp/go.mod \
 && GONOSUMDB=github.com/blakesmith/ar CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/grype ./cmd/grype \
 && test -z "$(git status --porcelain)"

# trivy v0.77.0 (4443afac). -modfile keeps the tag stamp.
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS trivy-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/aquasecurity/trivy.git \
 && git fetch --depth 1 origin tag v0.77.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "4443afacf0ed5869ea54462418ba06d9aaecdc0d" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && GOEXPERIMENT=jsonv2 go get -modfile=/tmp/go.mod golang.org/x/net@v0.65.0 \
 && CGO_ENABLED=0 GOEXPERIMENT=jsonv2 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/trivy ./cmd/trivy \
 && test -z "$(git status --porcelain)"

# dhi.io/python:3.13-debian13-dev — digest pinned (DOCKER-BUILD-003 / CI-026)
FROM dhi.io/python:3.13-debian13-dev@sha256:a2837817159712909e14bdbdaa6410dfca6e595a70a8b761751d95b491854b22

LABEL org.opencontainers.image.title="ci-supply-chain" \
      org.opencontainers.image.description="Short-lived CI toolchain image for SBOM generation and vulnerability/license gates: syft, grype, trivy, grant. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/commondevops" \
      org.opencontainers.image.url="https://hub.docker.com/r/pirlruc/ci-supply-chain" \
      org.opencontainers.image.documentation="https://hub.docker.com/r/pirlruc/ci-supply-chain" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="Apache-2.0"

COPY --from=syft-build /out/syft /usr/local/bin/syft
COPY --from=grype-build /out/grype /usr/local/bin/grype
COPY --from=trivy-build /out/trivy /usr/local/bin/trivy
COPY --from=grant-build /out/grant /usr/local/bin/grant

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
