#!/usr/bin/env bash
# Regression: Windows Perplexica auto-config must use PERPLEXICA_PORT from .env,
# not a hard-coded 3004, for both the config call and the fallback message.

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

if grep -q 'Set-PerplexicaConfig -PerplexicaPort 3004' "$INSTALLER"; then
    fail "Perplexica config is hard-coded to port 3004"
fi
pass "Perplexica config is not hard-coded to port 3004"

grep -q -- '\$perplexicaPort = Get-ReadinessPort -Name "PERPLEXICA_PORT" -Default "3004"' "$INSTALLER" \
    || fail "PERPLEXICA_PORT is not read from .env for Perplexica config"
pass "PERPLEXICA_PORT is read from .env for Perplexica config"

grep -q -- 'complete setup at http://localhost:\$perplexicaPort' "$INSTALLER" \
    || fail "the Perplexica fallback message still names a fixed port"
pass "the Perplexica fallback message uses the configured port"
