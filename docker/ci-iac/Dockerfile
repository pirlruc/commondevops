# syntax=docker/dockerfile:1
# Org CI image for OpenTofu, tflint, sops, age, and ansible-lint.
# These tools stay off ci-lint. ci-lint remains workflow lint plus secrets/SAST.
#
# No HEALTHCHECK: short-lived CI toolchain (CLI job container), not a supervised
# service (DOCKER-RUN-002 / DOCKER-RUN-006).
#
# age, sops, tofu, and tflint are built from their tags on Go 1.27.
# Dependency overrides use -modfile so the binary records the tag
# instead of a dirty pseudo-version (SC-TRIAGE-002).

FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS age-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/FiloSottile/age.git \
 && git fetch --depth 1 origin tag v1.4.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "27282b6f4feedd127d810e21e119d1ca61fcbadb" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.62.0 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/age ./cmd/age \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/age-keygen ./cmd/age-keygen \
 && test -z "$(git status --porcelain)"

FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS sops-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/getsops/sops.git \
 && git fetch --depth 1 origin tag v3.13.3 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "26e2f4784ca61353082c32dbd987c25eda086dc9" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.62.0 golang.org/x/net@v0.65.0 golang.org/x/text@v0.45.0 google.golang.org/grpc@v1.86.0 github.com/go-jose/go-jose/v4@v4.1.9 \
 && go mod tidy -modfile=/tmp/go.mod \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/sops ./cmd/sops \
 && test -z "$(git status --porcelain)"

FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS tofu-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/opentofu/opentofu.git \
 && git fetch --depth 1 origin tag v1.13.14 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "6e8f8389e3dfe6eeb1f3857676b126144b25c640" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.62.0 golang.org/x/mod@v0.44.0 golang.org/x/net@v0.65.0 golang.org/x/text@v0.45.0 github.com/klauspost/compress@v1.21.0 google.golang.org/grpc@v1.86.0 github.com/go-jose/go-jose/v4@v4.1.9 \
 && go mod tidy -modfile=/tmp/go.mod \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w -X github.com/opentofu/opentofu/version.dev=no" -o /out/tofu ./cmd/tofu \
 && test -z "$(git status --porcelain)"

# tflint v0.66.0 verifies plugin signatures with golang.org/x/crypto/openpgp,
# which x/crypto 0.60 removed. The replace holds x/crypto at 0.59 while x/net
# moves to 0.65 (CVE-2026-97044, CVE-2026-97047).
FROM dhi.io/golang:1.27-debian13-dev@sha256:fd55930bc912d95b622025d9b92fd194423fd4dcd41fe19c76cf23d1b8510313 AS tflint-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/terraform-linters/tflint.git \
 && git fetch --depth 1 origin tag v0.66.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "682cb3563394ecef93f0974fc19588ba3a1afcdb" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go mod edit -modfile=/tmp/go.mod -replace=golang.org/x/crypto=golang.org/x/crypto@v0.59.0 \
 && go get -modfile=/tmp/go.mod golang.org/x/net@v0.65.0 \
 && go mod tidy -modfile=/tmp/go.mod \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/tflint . \
 && test -z "$(git status --porcelain)"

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
RUN uv export --quiet --frozen --project /lock --only-group image --no-emit-project --output-file /tmp/requirements.txt \
 && uv pip install --system --no-cache --no-deps --require-hashes -r /tmp/requirements.txt \
 && rm -rf /tmp/requirements.txt /lock

FROM dhi.io/python:3.13-debian13-dev@sha256:a2837817159712909e14bdbdaa6410dfca6e595a70a8b761751d95b491854b22

LABEL org.opencontainers.image.title="ci-iac" \
      org.opencontainers.image.description="Short-lived CI image for OpenTofu, tflint, sops, age, and ansible-lint. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/commondevops" \
      org.opencontainers.image.url="https://hub.docker.com/r/pirlruc/ci-iac" \
      org.opencontainers.image.documentation="https://hub.docker.com/r/pirlruc/ci-iac" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="Apache-2.0"

COPY --from=tofu-build /out/tofu /usr/local/bin/tofu
COPY --from=tflint-build /out/tflint /usr/local/bin/tflint
COPY --from=sops-build /out/sops /usr/local/bin/sops
COPY --from=age-build /out/age /out/age-keygen /usr/local/bin/
COPY --from=pybuild /usr/lib/python3.13/site-packages /usr/lib/python3.13/site-packages
COPY --from=pybuild \
  /usr/bin/ansible-lint \
  /usr/bin/ansible \
  /usr/bin/ansible-config \
  /usr/bin/ansible-galaxy \
  /usr/bin/ansible-inventory \
  /usr/bin/ansible-playbook \
  /usr/bin/ansible-vault \
  /usr/bin/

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

RUN printf 'ci:x:1000:1000::/home/ci:/bin/sh\n' >> /etc/passwd \
 && printf 'ci:x:1000:\n' >> /etc/group \
 && mkdir -p /home/ci \
 && chown -R 1000:1000 /home/ci /workspace
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +
USER 1000:1000

ENTRYPOINT []
CMD ["sh"]
