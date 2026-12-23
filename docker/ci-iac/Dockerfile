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

FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS age-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/FiloSottile/age.git \
 && git fetch --depth 1 origin tag v1.3.2 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "b74dce4cdbe35b5e5f66c06d9612b72f89028758" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.60.0 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/age ./cmd/age \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/age-keygen ./cmd/age-keygen \
 && test -z "$(git status --porcelain)"

FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS sops-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/getsops/sops.git \
 && git fetch --depth 1 origin tag v3.13.3 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "26e2f4784ca61353082c32dbd987c25eda086dc9" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.60.0 golang.org/x/net@v0.64.0 golang.org/x/text@v0.44.0 google.golang.org/grpc@v1.83.2 github.com/go-jose/go-jose/v4@v4.1.6 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/sops ./cmd/sops \
 && test -z "$(git status --porcelain)"

FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS tofu-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/opentofu/opentofu.git \
 && git fetch --depth 1 origin tag v1.13.12 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "a8c66aa9a311848e96a078ef0f6b7d65df149a0e" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go get -modfile=/tmp/go.mod golang.org/x/crypto@v0.60.0 golang.org/x/mod@v0.42.0 golang.org/x/net@v0.64.0 golang.org/x/text@v0.44.0 github.com/klauspost/compress@v1.20.3 google.golang.org/grpc@v1.83.2 github.com/go-jose/go-jose/v4@v4.1.6 \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w -X github.com/opentofu/opentofu/version.dev=no" -o /out/tofu ./cmd/tofu \
 && test -z "$(git status --porcelain)"

# tflint v0.66.0 verifies plugin signatures with golang.org/x/crypto/openpgp,
# which x/crypto 0.60 removed. The replace holds x/crypto at 0.59 while x/net
# moves to 0.64 (CVE-2026-97044, CVE-2026-97047).
FROM dhi.io/golang:1.27-debian13-dev@sha256:96d806c2db501bfef331362e2e63e046978fe86702beae0024cf0b243eb03bbd AS tflint-build
WORKDIR /src
RUN git init \
 && git remote add origin https://github.com/terraform-linters/tflint.git \
 && git fetch --depth 1 origin tag v0.66.0 \
 && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "682cb3563394ecef93f0974fc19588ba3a1afcdb" \
 && cp go.mod /tmp/go.mod && cp go.sum /tmp/go.sum \
 && go mod edit -modfile=/tmp/go.mod -replace=golang.org/x/crypto=golang.org/x/crypto@v0.59.0 \
 && go get -modfile=/tmp/go.mod golang.org/x/net@v0.64.0 \
 && go mod tidy -modfile=/tmp/go.mod \
 && CGO_ENABLED=0 go build -modfile=/tmp/go.mod -trimpath -ldflags="-s -w" -o /out/tflint . \
 && test -z "$(git status --porcelain)"

FROM dhi.io/python:3.13-debian13-dev@sha256:18f6171c15cd8c20ee977114a210b65d699485d62f5b63961a96b8f8f44bd647 AS pybuild
COPY --from=ghcr.io/astral-sh/uv:0.12.0@sha256:606e70c71c852d03f611b1e56a195d08648507018a7057fab82c4974c4eae105 \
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

FROM dhi.io/python:3.13-debian13-dev@sha256:18f6171c15cd8c20ee977114a210b65d699485d62f5b63961a96b8f8f44bd647

LABEL org.opencontainers.image.title="ci-iac" \
      org.opencontainers.image.description="Short-lived CI image for OpenTofu, tflint, sops, age, and ansible-lint. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/commondevops" \
      org.opencontainers.image.url="https://hub.docker.com/r/pirlruc/ci-iac" \
      org.opencontainers.image.documentation="https://hub.docker.com/r/pirlruc/ci-iac" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="MIT"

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
