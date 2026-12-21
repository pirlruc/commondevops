#!/usr/bin/env bash
# Install pinned common CI tooling into $HOME/.local/bin when PATH has
# no copy or another release.
# Optional: INSTALL_ONLY=actionlint,hadolint,shellcheck  (comma-separated).
#
# DHI-sourced tools (syft, grype, trivy, shellcheck in ci-supply-chain / ci-lint)
# are expected from ghcr.io/pirlruc/ci-supply-chain and ghcr.io/pirlruc/ci-lint —
# this script covers runner-host installs for workflows that do not yet run
# inside those images.
#
# Tool versions are NOT Dependabot-managed. Bump manually with matching *_SHA256.
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/fetch-verified.sh"
DEST="${HOME}/.local/bin"
mkdir -p "${DEST}"
export PATH="${DEST}:${PATH}"
# Two installs on one machine must not share a download.
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

# https://github.com/hadolint/hadolint/releases
HADOLINT_VERSION="${HADOLINT_VERSION:-2.15.1}"
HADOLINT_SHA256="${HADOLINT_SHA256:-c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507}"
# https://github.com/rhysd/actionlint/releases
ACTIONLINT_VERSION="${ACTIONLINT_VERSION:-1.7.12}"
ACTIONLINT_SHA256="${ACTIONLINT_SHA256:-8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8}"
# https://github.com/koalaman/shellcheck/releases
SHELLCHECK_VERSION="${SHELLCHECK_VERSION:-0.12.0}"
SHELLCHECK_SHA256="${SHELLCHECK_SHA256:-28827970d4166f58329182a0593f506ea54b40e34f18414ff43392baff9dc754}"
# https://github.com/gitleaks/gitleaks/releases
GITLEAKS_VERSION="${GITLEAKS_VERSION:-8.30.1}"
GITLEAKS_SHA256="${GITLEAKS_SHA256:-551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb}"
# https://github.com/aquasecurity/trivy/releases
TRIVY_VERSION="${TRIVY_VERSION:-0.77.0}"
TRIVY_SHA256="${TRIVY_SHA256:-c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6}"
# https://github.com/anchore/syft/releases
SYFT_VERSION="${SYFT_VERSION:-1.57.2}"
SYFT_SHA256="${SYFT_SHA256:-ad92bd3ec1b94a3df01d4d0aec199afa9c42b72e86da436ff5f837914d32706b}"
# https://github.com/anchore/grype/releases
GRYPE_VERSION="${GRYPE_VERSION:-0.122.1}"
GRYPE_SHA256="${GRYPE_SHA256:-f1ba7e2917ee1395618de20a98da0aa7c0fb1788927797651047c50502a37538}"
# https://github.com/anchore/grant/releases
GRANT_VERSION="${GRANT_VERSION:-0.8.0}"
GRANT_SHA256="${GRANT_SHA256:-d0e545dd4ce42566c1a0fc97c355777a4ad0375f67508359ade40d1d80a11074}"
# https://github.com/mvdan/sh/releases
SHFMT_VERSION="${SHFMT_VERSION:-3.15.0}"
SHFMT_SHA256="${SHFMT_SHA256:-f2492d84c0608cccadabf7b1f94f0b669352f17c5d19ecac5f1418b6835f5e41}"
# https://github.com/lycheeverse/lychee/releases
LYCHEE_VERSION="${LYCHEE_VERSION:-0.24.2}"
LYCHEE_SHA256="${LYCHEE_SHA256:-1f4e0ef7f6554a6ed33dd7ac144fb2e1bbed98598e7af973042fc5cd43951c9a}"

should_install() {
	local name="$1"
	local only="${INSTALL_ONLY:-}"
	if [[ -z "${only}" ]]; then
		return 0
	fi
	[[ ",${only}," == *",${name},"* ]]
}

# The release a tool reports, or nothing. A source build in the CI images prints
# "dev" or 0.0.x, which is no release.
tool_release() {
	local name="$1" flag="--version" text
	[[ "${name}" == "gitleaks" ]] && flag="version"
	text="$("${name}" "${flag}" 2>&1 </dev/null || true)"
	if [[ "${text}" =~ (^|[^0-9.])([0-9]+\.[0-9]+\.[0-9]+)([^0-9.]|$) && "${BASH_REMATCH[2]}" != 0.0.* ]]; then
		echo "${BASH_REMATCH[2]}"
	fi
}

# CI-039: a runner ships its own shellcheck, so presence on PATH is not enough.
install_pinned() {
	local name="$1" pin_name="${1^^}_VERSION" pinned found
	shift
	pinned="${!pin_name}"
	if ! should_install "${name}"; then
		return 0
	fi
	if command -v "${name}" >/dev/null 2>&1; then
		found="$(tool_release "${name}")"
		if [[ "${found}" == "${pinned}" ]]; then
			echo "${name} ${pinned}: already on PATH ($(command -v "${name}"))"
			return 0
		fi
		if [[ -z "${found}" ]]; then
			echo "note: ${name} on PATH ($(command -v "${name}")) reports no release, so it was not compared with ${pinned}"
			return 0
		fi
		echo "${name} ${found} on PATH is not the pinned ${pinned}"
	fi
	echo "Installing ${name} ${pinned}…"
	"$@"
	hash -r
	found="$(tool_release "${name}")"
	if [[ "${found}" != "${pinned}" ]]; then
		echo "error: ${name} on PATH is '${found:-missing}' after the install, not ${pinned} (PATH=${PATH})" >&2
		return 1
	fi
}

# Download a program, or one member of an archive, into DEST.
install_program() {
	local name="$1" url="$2" sum="$3"
	fetch_verified "${url}" "${WORK}/${name}" "${sum}" || return 1
	install -m 0755 "${WORK}/${name}" "${DEST}/${name}"
}
install_member() {
	local name="$1" url="$2" sum="$3" member="${4:-$1}"
	fetch_verified "${url}" "${WORK}/${name}.archive" "${sum}" || return 1
	tar -xf "${WORK}/${name}.archive" -C "${WORK}" "${member}" || return 1
	install -m 0755 "${WORK}/${member}" "${DEST}/${name}"
}

GH="https://github.com"
install_pinned hadolint install_program hadolint \
	"${GH}/hadolint/hadolint/releases/download/v${HADOLINT_VERSION}/hadolint-linux-x86_64" "${HADOLINT_SHA256}"
install_pinned actionlint install_member actionlint \
	"${GH}/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_linux_amd64.tar.gz" "${ACTIONLINT_SHA256}"
install_pinned shellcheck install_member shellcheck \
	"${GH}/koalaman/shellcheck/releases/download/v${SHELLCHECK_VERSION}/shellcheck-v${SHELLCHECK_VERSION}.linux.x86_64.tar.xz" "${SHELLCHECK_SHA256}" \
	"shellcheck-v${SHELLCHECK_VERSION}/shellcheck"
install_pinned gitleaks install_member gitleaks \
	"${GH}/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" "${GITLEAKS_SHA256}"
install_pinned trivy install_member trivy \
	"${GH}/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" "${TRIVY_SHA256}"
install_pinned syft install_member syft \
	"${GH}/anchore/syft/releases/download/v${SYFT_VERSION}/syft_${SYFT_VERSION}_linux_amd64.tar.gz" "${SYFT_SHA256}"
install_pinned grype install_member grype \
	"${GH}/anchore/grype/releases/download/v${GRYPE_VERSION}/grype_${GRYPE_VERSION}_linux_amd64.tar.gz" "${GRYPE_SHA256}"
install_pinned grant install_member grant \
	"${GH}/anchore/grant/releases/download/v${GRANT_VERSION}/grant_${GRANT_VERSION}_linux_amd64.tar.gz" "${GRANT_SHA256}"
install_pinned shfmt install_program shfmt \
	"${GH}/mvdan/sh/releases/download/v${SHFMT_VERSION}/shfmt_v${SHFMT_VERSION}_linux_amd64" "${SHFMT_SHA256}"
install_pinned lychee install_member lychee \
	"${GH}/lycheeverse/lychee/releases/download/lychee-v${LYCHEE_VERSION}/lychee-x86_64-unknown-linux-gnu.tar.gz" "${LYCHEE_SHA256}" \
	"lychee-x86_64-unknown-linux-gnu/lychee"

echo "Tool install complete. PATH=${PATH}"
# Later steps do not inherit this process PATH. The private images already
# have the binaries; a public image only has the copies under DEST.
if [[ -n "${GITHUB_PATH:-}" ]]; then
	echo "${DEST}" >>"${GITHUB_PATH}"
fi
echo "Note: prefer ghcr.io/pirlruc/ci-lint and ghcr.io/pirlruc/ci-supply-chain for DHI-pinned toolchain images when available."
