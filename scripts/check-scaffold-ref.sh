#!/bin/sh
# CMN-VERIFY-001-T2. The SCAFFOLD_REF fallback matches the newest tag, or the
# top changelog version when that version is newer than the newest tag.
set -eu

setup="${1:-scripts/setup-library-submodules.sh}"
changelog="${2:-CHANGELOG.md}"

if [ "${1:-}" = "--self-test" ]; then
	dir="$(mktemp -d)"
	trap 'rm -rf "$dir"' EXIT
	mkdir -p "$dir/scripts"
	printf '%s\n' "SCAFFOLD_REF=\"\${SCAFFOLD_REF:-1.2.0}\"" >"$dir/scripts/setup-library-submodules.sh"
	printf '%s\n' '## [Unreleased]' '## [1.2.0] - 2026-01-01' >"$dir/CHANGELOG.md"
	git -C "$dir" init -q
	git -C "$dir" config user.email test@example.com
	git -C "$dir" config user.name test
	git -C "$dir" add .
	git -C "$dir" commit -q -m init
	git -C "$dir" tag 1.1.0
	if ! sh "$0" "$dir/scripts/setup-library-submodules.sh" "$dir/CHANGELOG.md"; then
		echo "error: self-test: newer changelog version was rejected" >&2
		exit 1
	fi
	printf '%s\n' "SCAFFOLD_REF=\"\${SCAFFOLD_REF:-1.0.0}\"" >"$dir/scripts/setup-library-submodules.sh"
	if sh "$0" "$dir/scripts/setup-library-submodules.sh" "$dir/CHANGELOG.md"; then
		echo "error: self-test: an older fallback was accepted" >&2
		exit 1
	fi
	echo "scaffold ref self-test ok"
	exit 0
fi

if [ ! -f "${setup}" ]; then
	echo "note: ${setup} is missing; skipping SCAFFOLD_REF check"
	exit 0
fi
root="$(git -C "$(dirname "${setup}")" rev-parse --show-toplevel)"
newest="$(git -C "${root}" describe --tags --abbrev=0)"
default="$(grep -E '^SCAFFOLD_REF=' "${setup}" | sed 's/.*:-\([^}]*\)}.*/\1/')"
if [ -z "${default}" ]; then
	echo "error: could not parse SCAFFOLD_REF default from ${setup}" >&2
	exit 1
fi
changelog_version=""
if [ -f "${changelog}" ]; then
	changelog_version="$(grep -E '^## \[[0-9]+\.[0-9]+\.[0-9]+\]' "${changelog}" | head -n 1 | sed 's/^## \[\([^]]*\)\].*/\1/')"
fi
echo "SCAFFOLD_REF default=${default} newest tag=${newest} changelog=${changelog_version}"
if [ "${default}" = "${newest}" ]; then
	exit 0
fi
if [ -n "${changelog_version}" ] && [ "${default}" = "${changelog_version}" ]; then
	higher="$(printf '%s\n%s\n' "${newest}" "${default}" | sort -V | tail -n 1)"
	if [ "${higher}" = "${default}" ] && [ "${default}" != "${newest}" ]; then
		echo "release commit: fallback matches the changelog and is newer than ${newest}"
		exit 0
	fi
fi
echo "error: SCAFFOLD_REF ${default} is not ${newest} or a newer changelog version" >&2
exit 1
