#!/usr/bin/env bash
# Regression: session cleanup must read mtimes with a macOS-safe stat. GNU
# `stat -c%Y` fails on macOS, and the fallback `|| echo 0` makes every session
# look 1970-old, so cleanup deletes live sessions.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MANAGER="$ROOT_DIR/extensions/services/token-spy/session-manager.sh"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

if grep -q 'mtime=$(stat -c%Y "$f"' "$MANAGER"; then
    fail "enforce_count_limit still reads mtime with GNU-only stat -c%Y"
fi
pass "enforce_count_limit does not read mtime with GNU-only stat -c%Y"

grep -q 'mtime=$(portable_mtime "$f")' "$MANAGER" \
    || fail "enforce_count_limit does not use portable_mtime"
pass "enforce_count_limit uses portable_mtime"

grep -q 'portable_mtime() {' "$MANAGER" || fail "portable_mtime helper is missing"
grep -q 'stat -f %m' "$MANAGER" || fail "portable_mtime has no BSD stat branch"
pass "portable_mtime helper has a BSD stat branch"
