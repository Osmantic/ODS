#!/usr/bin/env bash
set -euo pipefail

# Regression tests for preflight and owner-lookup validation of Pixel owner usernames
# against ^[a-z_][a-z0-9_-]{0,31}$ across Linux/WSL and macOS installers.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PASS=0
FAIL=0

pass() { printf '[PASS] %s\n' "$1"; PASS=$((PASS + 1)); }
fail() { printf '[FAIL] %s\n' "$1" >&2; FAIL=$((FAIL + 1)); }

TEST_ROOT="$(mktemp -d)"
trap 'rm -rf -- "$TEST_ROOT"' EXIT

PREFLIGHT_SRC="$ROOT_DIR/installers/phases/01-preflight.sh"
FEATURES_SRC="$ROOT_DIR/installers/phases/03-features.sh"
MACOS_SRC="$ROOT_DIR/installers/macos/install-macos.sh"
PIXEL_HOST_SRC="$ROOT_DIR/installers/lib/pixel-host-install.sh"

# Extract standalone check functions without executing the rest of the installer scripts.
extract_fn() {
    local fn_name="$1" file="$2"
    awk -v fn="$fn_name" '
        $0 ~ "^" fn "\\(\\)" { capture=1 }
        capture { print }
        capture && /^}/ { exit }
    ' "$file"
}

PREFLIGHT_FN="$(extract_fn '_phase01_check_pixel_owner_username' "$PREFLIGHT_SRC")"
MACOS_FN="$(extract_fn '_macos_check_pixel_owner_username' "$MACOS_SRC")"
[[ -n "$PREFLIGHT_FN" ]] || { echo "FATAL: missing _phase01_check_pixel_owner_username" >&2; exit 1; }
[[ -n "$MACOS_FN" ]] || { echo "FATAL: missing _macos_check_pixel_owner_username" >&2; exit 1; }

# ── 1. ods_pixel_valid_owner_username & ods_pixel_install_owner ──────────────
test_pixel_host_owner() (
    set -euo pipefail
    source "$PIXEL_HOST_SRC"

    valid_cases=("moham" "_svc" "user_1-a" "a1234567890123456789012345678901") # 32 chars max
    for u in "${valid_cases[@]}"; do
        ods_pixel_valid_owner_username "$u" || { echo "expected valid: $u" >&2; return 1; }
    done

    invalid_cases=("" "root" "Moham" "john.doe" "1user" "bad user" "-lead" "a12345678901234567890123456789012") # 33 chars
    for u in "${invalid_cases[@]}"; do
        if ods_pixel_valid_owner_username "$u"; then
            echo "expected invalid: '$u'" >&2
            return 1
        fi
    done

    # Enforce locale-independent C collation even if LC_ALL=en_US.UTF-8 or C.UTF-8
    if (LC_ALL=C.UTF-8 ods_pixel_valid_owner_username "Moham"); then
        echo "uppercase slipped past locale check" >&2
        return 1
    fi

    # Stub id so ods_pixel_install_owner tests naming logic deterministically
    id() { return 0; }

    local err_out rc=0
    err_out="$(INSTALL_USER="Moham" ods_pixel_install_owner 2>&1)" || rc=$?
    [[ "$rc" -ne 0 ]] || { echo "ods_pixel_install_owner accepted Moham" >&2; return 1; }
    [[ "$err_out" == *"Moham"* && "$err_out" == *'^[a-z_][a-z0-9_-]{0,31}$'* ]] || {
        echo "unexpected error message for Moham: $err_out" >&2
        return 1
    }

    rc=0
    err_out="$(INSTALL_USER="root" SUDO_USER="" USER="" ods_pixel_install_owner 2>&1)" || rc=$?
    [[ "$rc" -ne 0 && "$err_out" == *"Pixel requires a non-root ODS install owner"* ]] || {
        echo "unexpected root error message: $err_out" >&2
        return 1
    }

    local ok_owner
    ok_owner="$(INSTALL_USER="moham_1" ods_pixel_install_owner)"
    [[ "$ok_owner" == "moham_1" ]] || { echo "unexpected owner output: $ok_owner" >&2; return 1; }
)
if test_pixel_host_owner; then
    pass "pixel-host-install validates owner username and emits actionable errors"
else
    fail "pixel-host-install owner validation failed"
fi

# ── 2. Phase 01 preflight username check ─────────────────────────────────────
run_phase01_case() (
    local test_user="$1" enable_pixel="$2" resolved_mode="${3:-}"
    eval "$PREFLIGHT_FN"
    error() { printf 'PREFLIGHT_ERROR:%s\n' "$*" >&2; return 1; }
    id() { printf '%s\n' "$test_user"; }
    if [[ -n "$resolved_mode" ]]; then
        ods_pixel_resolve_enablement() { printf '%s\n' "$resolved_mode"; }
    fi
    ENABLE_PIXEL="$enable_pixel"
    unset PIXEL_SERVICE_USER INSTALL_USER SUDO_USER PIXEL_AGENT_MODE
    USER="$test_user"
    _phase01_check_pixel_owner_username
)

for bad in "Moham" "john.doe" "1user" "bad user" "a12345678901234567890123456789012"; do
    out=""
    rc=0
    out="$(run_phase01_case "$bad" "true" 2>&1)" || rc=$?
    if [[ "$rc" -ne 0 && "$out" == *"PREFLIGHT_ERROR:"* && "$out" == *"$bad"* && "$out" != *"No such file"* ]]; then
        pass "phase 01 rejects invalid Pixel username: $bad"
    else
        fail "phase 01 failed to reject '$bad' cleanly (rc=$rc out=$out)"
    fi
done

for good in "moham" "_svc" "user_1-a" "a1234567890123456789012345678901"; do
    if run_phase01_case "$good" "true" >/dev/null 2>&1; then
        pass "phase 01 accepts valid Pixel username: $good"
    else
        fail "phase 01 unexpectedly rejected valid username: $good"
    fi
done

if run_phase01_case "Moham" "false" >/dev/null 2>&1; then
    pass "phase 01 bypasses Pixel username check when ENABLE_PIXEL=false"
else
    fail "phase 01 should skip check when ENABLE_PIXEL=false"
fi

if run_phase01_case "Moham" "auto" "hermes" >/dev/null 2>&1; then
    pass "phase 01 bypasses Pixel username check when auto mode resolves to hermes"
else
    fail "phase 01 should skip check when host resolves Pixel=auto to hermes"
fi

if ! run_phase01_case "Moham" "auto" "pixel" >/dev/null 2>&1; then
    pass "phase 01 rejects invalid username when auto mode resolves to pixel"
else
    fail "phase 01 should reject invalid username when host resolves Pixel=auto to pixel"
fi

# ── 3. Phase 03 defense-in-depth username check (real 03-features.sh source) ─
run_phase03_case() (
    local test_user="$1" enable_pixel="$2"
    local dir="$TEST_ROOT/p03-${test_user//[^a-zA-Z0-9]/_}-$enable_pixel"
    mkdir -p "$dir/src/installers/lib" "$dir/install" "$dir/home"
    cp "$ROOT_DIR/installers/lib/pixel-integration.sh" "$dir/src/installers/lib/pixel-integration.sh"
    SCRIPT_DIR="$dir/src"
    INSTALL_DIR="$dir/install"
    HOME="$dir/home"
    INTERACTIVE=false
    DRY_RUN=false
    TIER=1
    ODS_MODE=local
    GPU_COUNT=0
    GPU_BACKEND=cpu
    HOST_ARCH=x86_64
    MAX_CONTEXT=32768
    ENABLE_VOICE=false
    ENABLE_WORKFLOWS=false
    ENABLE_RAG=false
    ENABLE_RECOMMENDED=false
    ENABLE_HERMES=false
    ENABLE_OPENCODE=false
    ENABLE_COMFYUI=false
    ENABLE_LANGFUSE=false
    ENABLE_OPEN_WEBUI=true
    ENABLE_PIXEL="$enable_pixel"
    PIXEL_SERVICE_USER="$test_user"
    ods_progress() { :; }
    show_phase() { :; }
    ai() { printf 'AI:%s\n' "$*"; }
    ai_warn() { :; }
    ai_bad() { printf 'AI_BAD:%s\n' "$*" >&2; }
    log() { :; }
    warn() { :; }
    error() { printf 'ERROR:%s\n' "$*" >&2; return 1; }
    ods_pixel_resolve_enablement() {
        [[ "$1" == "false" ]] && printf '%s\n' hermes || printf '%s\n' pixel
    }
    ods_pixel_model_route_class() { printf '%s\n' local; }
    source "$FEATURES_SRC"
)

out_p03=""
rc_p03=0
out_p03="$(run_phase03_case "Moham" "true" 2>&1)" || rc_p03=$?
if [[ "$rc_p03" -ne 0 && "$out_p03" == *"AI_BAD:Pixel cannot run under username 'Moham'"* ]]; then
    pass "phase 03 blocks invalid Pixel username when ENABLE_PIXEL_RUNTIME=true"
else
    fail "phase 03 did not block invalid username cleanly (rc=$rc_p03 out=$out_p03)"
fi

if run_phase03_case "Moham" "false" >/dev/null 2>&1; then
    pass "phase 03 allows non-matching username when ENABLE_PIXEL=false"
else
    fail "phase 03 should not block username when ENABLE_PIXEL=false"
fi

# ── 4. macOS install-macos.sh preflight username check ───────────────────────
run_macos_case() (
    local test_user="$1" enable_pixel="$2"
    eval "$MACOS_FN"
    ai_err() { printf 'MACOS_ERR:%s\n' "$*" >&2; }
    ai() { printf 'MACOS_INFO:%s\n' "$*"; }
    ENABLE_PIXEL="$enable_pixel"
    INSTALL_USER="$test_user"
    unset SUDO_USER
    _macos_check_pixel_owner_username
)

out_mac=""
rc_mac=0
out_mac="$(run_macos_case "john.doe" "true" 2>&1)" || rc_mac=$?
if [[ "$rc_mac" -ne 0 && "$out_mac" == *"MACOS_ERR:Username 'john.doe' is not valid for native Pixel services."* ]]; then
    pass "install-macos.sh rejects invalid Pixel username upfront"
else
    fail "install-macos.sh failed to reject invalid username (rc=$rc_mac out=$out_mac)"
fi

if run_macos_case "pratham" "true" >/dev/null 2>&1 && run_macos_case "john.doe" "false" >/dev/null 2>&1; then
    pass "install-macos.sh accepts valid lowercase usernames and respects --no-pixel"
else
    fail "install-macos.sh unexpectedly rejected valid username or --no-pixel"
fi

echo "Result: $PASS passed, $FAIL failed"
[[ "$FAIL" -eq 0 ]]
