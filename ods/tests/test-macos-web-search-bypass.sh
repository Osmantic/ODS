#!/usr/bin/env bash
# A fresh or --force macOS install writes .env from the generator's template.
# An installer-time BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL must reach that
# file, validated like phase 06; without one the bypass stays off.
if [ "${BASH_VERSINFO[0]:-0}" -lt 4 ]; then
    for candidate in /opt/homebrew/bin/bash /usr/local/bin/bash; do
        [[ -x "$candidate" ]] && exec "$candidate" "$0" "$@"
    done
    echo "[FAIL] Bash 4+ is required" >&2
    exit 1
fi
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_GENERATOR="$ROOT_DIR/installers/macos/lib/env-generator.sh"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

# The generator only shells out for the Docker CPU budget and the hostname;
# neither is a property of the file under test.
STUB_DIR="$TMP_DIR/bin"
mkdir -p "$STUB_DIR"
printf '#!/bin/sh\nexit 1\n' > "$STUB_DIR/docker"
printf '#!/bin/sh\necho ods-test-mac\n' > "$STUB_DIR/hostname"
chmod +x "$STUB_DIR/docker" "$STUB_DIR/hostname"

# Usage: generate_env INSTALL_DIR — a forced install, as install-macos.sh runs
# the generator after loading its constants and tier map.
generate_env() {
    local install_dir="$1"
    mkdir -p "$install_dir/config/searxng"
    (
        export PATH="$STUB_DIR:$PATH"
        export ODS_INSTALL_DIR="$install_dir"
        export HOME="$TMP_DIR/home"
        # shellcheck source=/dev/null
        . "$ROOT_DIR/installers/macos/lib/constants.sh"
        # shellcheck source=/dev/null
        . "$ROOT_DIR/installers/macos/lib/tier-map.sh"
        # shellcheck source=/dev/null
        . "$ENV_GENERATOR"
        # shellcheck disable=SC2329  # called by generate_ods_env
        calculate_llama_cpu_budget() { printf '4 1 8\n'; }
        SYSTEM_RAM_GB=64
        DOCKER_BACKEND="docker-desktop"
        ODS_MODEL_SWITCHBOARD="enabled"
        resolve_tier_config 1 || exit 3
        generate_ods_env "$install_dir" 1 true
    ) >"$install_dir/generate.log" 2>&1
}

bypass_lines() {
    grep -E '^BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=' "$1/.env"
}

default_dir="$TMP_DIR/default"
(unset BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL; generate_env "$default_dir") \
    || fail "generate_ods_env failed: $(tail -n 3 "$default_dir/generate.log")"
[[ "$(bypass_lines "$default_dir")" == "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false" ]] \
    || fail "fresh install must write the bypass exactly once as false, got: $(bypass_lines "$default_dir" | tr '\n' ' ')"
pass "fresh install writes BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false once"

opt_in_dir="$TMP_DIR/opt-in"
BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true generate_env "$opt_in_dir" \
    || fail "generate_ods_env failed: $(tail -n 3 "$opt_in_dir/generate.log")"
[[ "$(bypass_lines "$opt_in_dir")" == "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" ]] \
    || fail "installer opt-in was not written as true, got: $(bypass_lines "$opt_in_dir" | tr '\n' ' ')"
pass "installer-time bypass opt-in reaches the fresh .env"

invalid_dir="$TMP_DIR/invalid"
if BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=yes generate_env "$invalid_dir"; then
    fail "an invalid installer value was accepted"
fi
grep -q 'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL must be true or false.' "$invalid_dir/generate.log" \
    || fail "an invalid installer value failed without the expected message: $(tail -n 3 "$invalid_dir/generate.log")"
[[ ! -f "$invalid_dir/.env" ]] || fail "an invalid installer value still produced a .env"
pass "an invalid installer value stops the generator before .env is written"
