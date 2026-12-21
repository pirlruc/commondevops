#!/usr/bin/env bash
# Run a test command without network, then again with a moved clock (APP-TEST-001,
# APP-TEST-002). Setup runs online in the same container. The moved clock comes from
# libfaketime, which the image has or the setup installs. A program that does not
# use the C library, such as a static binary, keeps the real clock: CLOCK_PROBE
# asks the runtime under test, and the run fails when its clock did not move.
set -euo pipefail

: "${IMAGE:?}" "${TEST_COMMAND:?}"
SETUP_COMMAND="${SETUP_COMMAND:-}"
CLOCK_PROBE="${CLOCK_PROBE:-date +%s}"
SHIFT_DAYS="${SHIFT_DAYS:-400}"

fail() {
	echo "::error::$1"
	exit 1
}

[[ "${IMAGE}" == *@sha256:* ]] || fail "image needs a digest (CI-018)"
[[ "${SHIFT_DAYS}" =~ ^-?[0-9]+$ ]] || fail "shift_days is not a whole number"

box="hermetic-$$-${RANDOM}"
# The workspace is copied, so the test cannot change the checkout.
docker create --name "${box}" --entrypoint sleep -w /work "${IMAGE}" infinity >/dev/null
trap 'docker rm -f "${box}" >/dev/null' EXIT
docker cp -q . "${box}:/work"
docker start "${box}" >/dev/null
owner="$(docker exec "${box}" sh -c 'echo "$(id -u):$(id -g)"')"
docker exec -u 0 "${box}" chown -R "${owner}" /work

if [[ -n "${SETUP_COMMAND}" ]]; then
	echo "--- setup, online"
	docker exec "${box}" sh -ec "${SETUP_COMMAND}" || fail "the setup failed"
fi

for network in $(docker inspect -f '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}} {{end}}' "${box}"); do
	docker network disconnect "${network}" "${box}"
done
[[ "$(docker exec "${box}" cat /proc/net/route | wc -l)" -le 1 ]] || fail "the container still has a route"

echo "--- test, no network"
docker exec "${box}" sh -ec "${TEST_COMMAND}" || fail "the test failed without a network (APP-TEST-001)"

if [[ "${SHIFT_DAYS}" == 0 ]]; then
	echo "shift_days is 0: the second run is off"
	exit 0
fi

library="$(docker exec "${box}" sh -c 'find /usr/lib /usr/local/lib /lib -name "libfaketime.so*" 2>/dev/null | head -n 1')"
[[ -n "${library}" ]] || fail "the image has no libfaketime. Install the package faketime (Debian) or libfaketime (Alpine) in the setup"
shifted=(-e "LD_PRELOAD=${library}" -e "FAKETIME=$(printf '%+d' "${SHIFT_DAYS}")d" -e FAKETIME_DONT_FAKE_MONOTONIC=1)
real="$(date +%s)"
seen="$(docker exec "${shifted[@]}" "${box}" sh -ec "${CLOCK_PROBE}")"
[[ "${seen}" =~ ^[0-9]+$ ]] || fail "clock_probe did not print the seconds since 1970: ${seen}"
moved=$(((seen - real) / 3600 - SHIFT_DAYS * 24))
((moved >= -1 && moved <= 1)) || fail "the clock of the program under test did not move, so the second run would prove nothing"

echo "--- test, no network, clock moved by ${SHIFT_DAYS} days"
docker exec "${shifted[@]}" "${box}" sh -ec "${TEST_COMMAND}" || fail "the test passes today and fails on another date (APP-TEST-002)"
