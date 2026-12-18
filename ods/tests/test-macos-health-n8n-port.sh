#!/usr/bin/env bash
# Regression: macOS n8n health and readiness must follow N8N_PORT from .env,
# not the hard-coded 5678, in both the install loop and the readiness summary.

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

if grep -q 'HEALTH_URLS+=("http://127.0.0.1:5678/healthz")' "$INSTALLER"; then
    fail "n8n health URL is hard-coded to port 5678"
fi
pass "n8n health URL is not hard-coded to 5678"

if grep -q "printf 'n8n|http://127.0.0.1:5678/healthz|ods-n8n|http://localhost:5678" "$INSTALLER"; then
    fail "n8n readiness summary is hard-coded to port 5678"
fi
pass "n8n readiness summary is not hard-coded to 5678"

grep -q '_health_n8n_port="$(read_env_value "$INSTALL_DIR/.env" "N8N_PORT")"' "$INSTALLER" \
    || fail "N8N_PORT is not read from .env for n8n health"
pass "N8N_PORT is read from .env for n8n health"

grep -q '\[\[ "$_health_n8n_port" =~ ^\[0-9\]+\$ \]\] || _health_n8n_port="5678"' "$INSTALLER" \
    || fail "a non-numeric N8N_PORT does not fall back to 5678"
pass "non-numeric N8N_PORT falls back to 5678"
