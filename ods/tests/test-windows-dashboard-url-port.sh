#!/usr/bin/env bash
# Regression: the Windows desktop shortcut and success card must open the
# Dashboard and Open WebUI on their configured ports, not fixed 3001 and 3000.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALLER="$ROOT_DIR/installers/windows/install-windows.ps1"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

if grep -q '\$dashboardUrl  = "http://localhost:3001"' "$INSTALLER"; then
    fail "desktop shortcut URL is hard-coded to port 3001"
fi
pass "desktop shortcut URL is not hard-coded to port 3001"

grep -q '\$dashboardUrl  = "http://localhost:\$dashboardPort"' "$INSTALLER" \
    || fail "desktop shortcut does not use the resolved dashboard port"
pass "desktop shortcut uses the resolved dashboard port"

grep -q 'Write-SuccessCard -WebUIPort \$webuiPort -DashboardPort \$dashboardPort' "$INSTALLER" \
    || fail "success card does not receive the resolved ports"
pass "success card receives the resolved ports"
