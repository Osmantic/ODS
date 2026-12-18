#!/usr/bin/env bash
# Regression: macOS read_env_value must strip only a wrapping pair of double
# quotes. Stripping every quote corrupts values that contain quotes inside.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_GEN="${ENV_GEN:-$ROOT_DIR/installers/macos/lib/env-generator.sh}"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

pass() {
    echo "[PASS] $*"
}

body="$(awk '
    /^read_env_value\(\) [{]$/ { capture=1 }
    capture { print }
    capture && /^}$/ { exit }
' "$ENV_GEN")"
[[ -n "$body" ]] || fail "could not extract read_env_value"
eval "$body"

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

printf 'PLAIN=abc\nWRAPPED="abc"\nINNER=a"b"c\nCRLF=abc\r\nWRAPPED_INNER="a"b"c"\n' > "$tmp"

[[ "$(read_env_value "$tmp" PLAIN)" == "abc" ]] || fail "plain value changed"
pass "plain value is unchanged"

[[ "$(read_env_value "$tmp" WRAPPED)" == "abc" ]] || fail "wrapping quotes were not stripped"
pass "wrapping double quotes are stripped"

[[ "$(read_env_value "$tmp" INNER)" == 'a"b"c' ]] || fail "inner quotes were stripped"
pass "inner quotes are kept"

[[ "$(read_env_value "$tmp" WRAPPED_INNER)" == 'a"b"c' ]] || fail "wrapped value lost inner quotes"
pass "wrapped value keeps inner quotes"

[[ "$(read_env_value "$tmp" CRLF)" == "abc" ]] || fail "carriage return was not stripped"
pass "carriage returns are stripped"

[[ -z "$(read_env_value "$tmp" MISSING)" ]] || fail "missing key did not return empty"
pass "missing key returns empty"
