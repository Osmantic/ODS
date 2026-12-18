#!/usr/bin/env bash
# Regression: the Windows port preflight must check Whisper on WHISPER_PORT from
# .env when voice is enabled, not on a hard-coded 9000 or 9100.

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

if grep -qE '\$_whisperPortToCheck = \$\(if' "$PHASE"; then
    fail "Whisper preflight port is a hard-coded 9000/9100 choice"
fi
pass "Whisper preflight port is not a hard-coded 9000/9100 choice"

grep -q -- '-Name "WHISPER_PORT" -DefaultPort \$_whisperDefaultPort' "$PHASE" \
    || fail "WHISPER_PORT is not resolved from .env in the preflight"
pass "WHISPER_PORT is resolved from .env with the backend default"
