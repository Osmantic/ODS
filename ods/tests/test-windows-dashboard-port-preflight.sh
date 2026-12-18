#!/usr/bin/env bash
# Regression: the Windows port preflight must check the Dashboard and Dashboard
# API on the ports in .env (DASHBOARD_PORT, DASHBOARD_API_PORT), not on the
# hard-coded 3001 and 3002.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PHASE="$ROOT_DIR/installers/windows/phases/04-requirements.ps1"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

if grep -qE '"Dashboard"\s*=\s*3001' "$PHASE"; then
    fail "Dashboard port is hard-coded to 3001 in the preflight"
fi
if grep -qE '"Dashboard API"\s*=\s*3002' "$PHASE"; then
    fail "Dashboard API port is hard-coded to 3002 in the preflight"
fi
pass "Dashboard and Dashboard API ports are not hard-coded in the preflight"

grep -q -- '-Name "DASHBOARD_PORT" -DefaultPort 3001' "$PHASE" \
    || fail "DASHBOARD_PORT is not resolved from .env in the preflight"
grep -q -- '-Name "DASHBOARD_API_PORT" -DefaultPort 3002' "$PHASE" \
    || fail "DASHBOARD_API_PORT is not resolved from .env in the preflight"
pass "DASHBOARD_PORT and DASHBOARD_API_PORT are resolved from .env"
