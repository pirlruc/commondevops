#!/bin/sh
# SC-DEP-004: the gitlink of every submodule equals the commit that .github/submodule-pins.txt
# names for it (GS-PINALL-001). A submodule without a pin fails and is named, and so does a pin
# for a path that is not a submodule. Token-free, so a Dependabot gitsubmodule pull request
# fails closed on an untagged tip. sync-templates.sh refreshes this file and never the pins.
set -eu

ROOT="${CONSUMING_REPO_ROOT:-$(git rev-parse --show-toplevel)}"
cd "${ROOT}"
PINS=".github/submodule-pins.txt"

work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT
if [ -f .gitmodules ]; then
	git config --file .gitmodules --get-regexp '^submodule\..*\.path$' | awk '{ print $2 }' | sort >"${work}/paths"
else
	: >"${work}/paths"
fi
if [ ! -s "${work}/paths" ]; then
	echo "SC-DEP-004: no submodules"
	exit 0
fi
if [ ! -f "${PINS}" ]; then
	echo "SC-DEP-004: ${PINS} is missing; add one 'path tag sha' line per submodule" >&2
	exit 1
fi
sed -e 's/#.*//' -e '/^[[:space:]]*$/d' "${PINS}" >"${work}/pins"

status=0
while read -r path tag sha extra; do
	if [ -n "${extra:-}" ] || [ -z "${sha:-}" ] || ! printf '%s\n' "${sha}" | grep -qx '[0-9a-f]\{40\}'; then
		echo "SC-DEP-004: ${PINS}: '${path} ${tag:-} ${sha:-}' is not 'path tag sha'" >&2
		status=1
		continue
	fi
	if ! grep -qxF -- "${path}" "${work}/paths"; then
		echo "SC-DEP-004: ${PINS} pins ${path}, which is not a submodule" >&2
		status=1
	fi
done <"${work}/pins"

while read -r path; do
	pin="$(awk -v p="${path}" '$1 == p { print $2 " " $3 }' "${work}/pins")"
	if [ -z "${pin}" ]; then
		echo "SC-DEP-004: submodule ${path} has no pin in ${PINS}" >&2
		status=1
		continue
	fi
	tag="${pin% *}"
	expect="${pin#* }"
	link="$(git rev-parse "HEAD:${path}" 2>/dev/null || echo none)"
	if [ "${link}" != "${expect}" ]; then
		echo "SC-DEP-004: ${path} gitlink ${link} != ${tag} ${expect}" >&2
		status=1
		continue
	fi
	echo "SC-DEP-004: ${path} @ ${tag} (${expect})"
	if [ "${path}" = docs/guardrails ] && [ -f scripts/setup-library-submodules.sh ]; then
		default="$(grep -E '^GUARDRAILS_REF=' scripts/setup-library-submodules.sh | sed 's/.*:-\([^}]*\)}.*/\1/')"
		if [ "${default}" != "${tag}" ]; then
			echo "SC-DEP-004: GUARDRAILS_REF default ${default} != ${tag}" >&2
			status=1
		else
			echo "SC-DEP-004: GUARDRAILS_REF default ${default}"
		fi
	fi
done <"${work}/paths"
exit "${status}"
