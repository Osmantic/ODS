#!/usr/bin/env bash
# Regression: the macOS voice health probe must follow WHISPER_PORT from .env,
# not the hard-coded 9000. A moved Whisper port was reported unhealthy.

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

if grep -q 'HEALTH_URLS+=("http://127.0.0.1:9000/health")' "$INSTALLER"; then
    fail "Whisper health URL is hard-coded to port 9000"
fi
pass "Whisper health URL is not hard-coded to 9000"

grep -q '_health_whisper_port="$(read_env_value "$INSTALL_DIR/.env" "WHISPER_PORT")"' "$INSTALLER" \
    || fail "WHISPER_PORT is not read from .env for the voice health probe"
pass "WHISPER_PORT is read from .env for the voice health probe"

grep -q '\[\[ "$_health_whisper_port" =~ ^\[0-9\]+\$ \]\] || _health_whisper_port="9000"' "$INSTALLER" \
    || fail "a non-numeric WHISPER_PORT does not fall back to 9000"
pass "non-numeric WHISPER_PORT falls back to 9000"
