#!/usr/bin/env bash
# Regression: the macOS cloud-mode health probe must follow LITELLM_PORT from
# .env, not the hard-coded 4000. A user who moved LiteLLM to another port got
# a permanent "LiteLLM gateway" failure at the end of install.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALLER="$ROOT_DIR/installers/macos/install-macos.sh"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

url_line="$(grep -n 'HEALTH_URLS=("http://127.0.0.1:.*/health/readiness"' "$INSTALLER" || true)"
[[ -n "$url_line" ]] || fail "cloud LiteLLM readiness URL not found in install-macos.sh"

if grep -q 'HEALTH_URLS=("http://127.0.0.1:4000/health/readiness"' "$INSTALLER"; then
    fail "cloud LiteLLM readiness URL is hard-coded to port 4000"
fi
pass "cloud LiteLLM readiness URL is not hard-coded to 4000"

grep -q '_health_litellm_port="$(read_env_value "$INSTALL_DIR/.env" "LITELLM_PORT")"' "$INSTALLER" \
    || fail "LITELLM_PORT is not read from .env for the cloud health probe"
pass "LITELLM_PORT is read from .env for the cloud health probe"

grep -q '\[\[ "$_health_litellm_port" =~ ^\[0-9\]+\$ \]\] || _health_litellm_port="4000"' "$INSTALLER" \
    || fail "a non-numeric LITELLM_PORT does not fall back to 4000"
pass "non-numeric LITELLM_PORT falls back to 4000"
