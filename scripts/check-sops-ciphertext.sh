#!/bin/sh
# SOPS-SEC-001/002/003 and SOPS-LINT-001. Proves ciphertext. Does not decrypt.
set -eu

ROOT="${1:-.}"
REQUIRE_FILES="${2:-${REQUIRE_FILES:-false}}"
cd "${ROOT}"

if [ -n "${SOPS_AGE_KEY:-}${AGE_SECRET_KEY:-}${SOPS_AGE_KEY_FILE:-}" ]; then
	echo "SOPS-SEC-003: an Age private key is present in the environment" >&2
	exit 1
fi

files="$(find . -type f -name '*.sops.*' ! -name '.sops.yaml' ! -name '.sops.yml' ! -path './vendor/*' ! -path './docs/guardrails/*' ! -path './.github/scaffold/*' ! -path '*/.git/*' || true)"
config=""
if [ -f .sops.yaml ]; then
	config=".sops.yaml"
fi

if [ -z "${files}" ] && [ "${REQUIRE_FILES}" = "true" ]; then
	echo "SOPS-SEC-001: require_files is true but no *.sops.* files were found" >&2
	exit 1
fi

if [ -z "${files}" ] && [ -z "${config}" ]; then
	echo "no sops files; encryption check skipped"
	exit 0
fi

if [ -n "${files}" ] && [ -z "${config}" ]; then
	echo "SOPS-SEC-002: sops files exist and .sops.yaml is missing" >&2
	exit 1
fi

if [ -n "${config}" ]; then
	if grep -q 'age1replace-with-the-operator-public-key' "${config}"; then
		echo "SOPS-SEC-002: .sops.yaml still names the placeholder recipient" >&2
		exit 1
	fi
	if ! grep -E -q 'age1[0-9a-z]{20,}' "${config}"; then
		echo "SOPS-SEC-002: .sops.yaml names no age recipient" >&2
		exit 1
	fi
fi

# Every value outside the sops metadata is ciphertext, unless the metadata of the
# file declares that sops left it in plain text. Key names are printed, no value.
# -I keeps the checked repository off the import path.
check_leaves() {
	python3 -I - "$1" <<'PY'
import configparser
import json
import re
import sys

PATH = sys.argv[1]
CIPHER = re.compile(r"ENC\[AES256_GCM,[^\]]*\]")


def plaintext_allowed(meta, keys):
    """The selection rules of sops: a suffix or a regex over the keys of the path."""
    if meta.get("encrypted_regex"):
        return not any(re.search(meta["encrypted_regex"], key) for key in keys)
    if meta.get("encrypted_suffix"):
        return not any(key.endswith(meta["encrypted_suffix"]) for key in keys)
    if meta.get("unencrypted_regex"):
        return any(re.search(meta["unencrypted_regex"], key) for key in keys)
    suffix = meta.get("unencrypted_suffix") or "_unencrypted"
    return any(key.endswith(suffix) for key in keys)


def plaintext(node, meta, keys):
    """Yield the path of each value that has to be ciphertext and is not."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from plaintext(value, meta, [*keys, str(key)])
    elif isinstance(node, list):
        for value in node:
            yield from plaintext(value, meta, keys)
    elif node is None or node == "":
        return
    elif not (isinstance(node, str) and CIPHER.fullmatch(node)) and not plaintext_allowed(meta, keys):
        yield ".".join(keys)


def dotenv(text):
    """KEY=value lines. The metadata keys start with sops_."""
    data, meta = {}, {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError("a line has no '='")
        if key.startswith("sops_"):
            meta[key.removeprefix("sops_")] = value
        elif key in data:
            raise ValueError("a key is there twice")
        else:
            data[key] = value
    return [{**data, "sops": meta}]


def ini(text):
    """Sections of keys. The keys before the first section have no section name."""
    parser = configparser.ConfigParser(interpolation=None, default_section="\0")
    parser.optionxform = str
    parser.read_string("[\0top]\n" + text)
    top = dict(parser["\0top"]) if parser.has_section("\0top") else {}
    sections = {name: dict(parser[name]) for name in parser.sections() if name != "\0top"}
    return [{**top, **sections}]


def documents(text):
    """Read the format from the name. A binary file is stored as JSON."""
    if text.lstrip().startswith("{"):
        return [json.loads(text)]
    if PATH.endswith(".env"):
        return dotenv(text)
    if PATH.endswith(".ini"):
        return ini(text)
    import yaml

    return [document for document in yaml.safe_load_all(text) if document is not None]


try:
    with open(PATH, encoding="utf-8") as handle:
        loaded = documents(handle.read())
    if not loaded or not all(isinstance(document, dict) for document in loaded):
        raise ValueError("not a mapping")
    found = []
    for document in loaded:
        meta = document.pop("sops", None) or {}
        found += plaintext(document, meta, [])
except ImportError:
    print(f"SOPS-SEC-001: {PATH} cannot be read: python3 has no PyYAML", file=sys.stderr)
    sys.exit(1)
except Exception as error:  # Any reader error means that nothing is proven.
    print(f"SOPS-SEC-001: {PATH} cannot be read ({type(error).__name__})", file=sys.stderr)
    sys.exit(1)
for leaf in found:
    print(f"SOPS-SEC-001: {PATH} has a plaintext value at {leaf}", file=sys.stderr)
sys.exit(1 if found else 0)
PY
}

while IFS= read -r file; do
	[ -n "${file}" ] || continue
	if ! grep -E -q '(^sops:|"sops"[[:space:]]*:|^\[sops\]|^sops_(version=|mac=|lastmodified=|age=|pgp=|kms=|gcp_kms=|azure_kv=))' "${file}"; then
		echo "SOPS-SEC-001: ${file} has no sops metadata" >&2
		exit 1
	fi
	if ! grep -q 'ENC\[AES256_GCM' "${file}"; then
		echo "SOPS-SEC-001: ${file} has no AES256_GCM ciphertext" >&2
		exit 1
	fi
	if grep -E -q 'BEGIN .*PRIVATE KEY' "${file}"; then
		echo "SOPS-SEC-003: ${file} contains a private key block" >&2
		exit 1
	fi
	check_leaves "${file}" || exit 1
done <<EOF
${files}
EOF

echo "sops ciphertext ok"
