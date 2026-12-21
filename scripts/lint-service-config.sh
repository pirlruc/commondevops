#!/usr/bin/env bash
# Ask a service to check its own configuration (CI-035). Usage:
#   CONFIGS="path per line" [IMAGE=name@sha256:...] [HOSTS="names"] lint-service-config.sh nginx|caddy|systemd
# nginx and Caddy run in a container without a network.
set -euo pipefail

kind="${1:?usage: $0 nginx|caddy|systemd}"
status=0

check_nginx() {
	local hosts=() host
	for host in ${HOSTS:-}; do
		hosts+=(--add-host "${host}:127.0.0.1")
	done
	docker run --rm --network none "${hosts[@]}" -v "$(dirname "$1"):/config:ro" --entrypoint nginx "${IMAGE}" \
		-t -c "/config/$(basename "$1")"
}

check_caddy() {
	docker run --rm --network none -v "$(dirname "$1"):/config:ro" --entrypoint caddy "${IMAGE}" \
		validate --adapter caddyfile --config "/config/$(basename "$1")"
}

# systemd ends with 0 for an unknown key, and with 1 for a program that is only
# on the server. So the messages count, and not the exit status.
check_systemd() {
	local found
	found="$(systemd-analyze verify --man=no "$1" 2>&1 | grep -F "$(basename "$1" | sed 's/@.*/@/')" |
		grep -vE ': Command .* is not executable: No such file or directory$' || true)"
	[[ -z "${found}" ]] && return 0
	echo "${found}"
	return 1
}

check() {
	case "${kind}" in
	nginx) check_nginx "$1" ;;
	caddy) check_caddy "$1" ;;
	systemd) check_systemd "$1" ;;
	*)
		echo "::error::${kind} is not one of nginx, caddy, systemd"
		return 1
		;;
	esac
}

count=0
while read -r config; do
	[[ -n "${config}" ]] || continue
	count=$((count + 1))
	if [[ ! -f "${config}" ]]; then
		echo "::error::${config} does not exist"
		status=1
	elif check "$(realpath "${config}")"; then
		echo "ok: ${config}"
	else
		echo "::error::${kind} rejects ${config}"
		status=1
	fi
done <<<"${CONFIGS:-}"
if ((count == 0)); then
	echo "::error::no ${kind} configuration to check (CI-035)"
	status=1
fi
exit "${status}"
