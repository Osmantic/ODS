#!/usr/bin/env bash
# Intel Macs install with CPU inference.
#
# get_apple_silicon_info must recognise an Intel Mac (x86_64) separately from
# Apple Silicon and from unknown architectures, and the macOS tier map must give
# Intel Macs the small CPU tier whatever their RAM, because on the CPU speed,
# not memory, limits the model size. uname and sysctl are stubbed, so this runs
# on any host.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

PASS=0
FAIL=0
pass() { echo "[PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "[FAIL] $1"; FAIL=$((FAIL + 1)); }

# Prints the detection results for a stubbed machine.
detect() {
    local arch="$1" brand="$2" cores="$3"
    STUB_ARCH="$arch" STUB_BRAND="$brand" STUB_CORES="$cores" bash -c '
        set -euo pipefail
        uname() { printf "%s\n" "$STUB_ARCH"; }
        sysctl() {
            case "$2" in
                machdep.cpu.brand_string) printf "%s\n" "$STUB_BRAND" ;;
                hw.physicalcpu) printf "%s\n" "$STUB_CORES" ;;
                *) printf "0\n" ;;
            esac
        }
        system_profiler() { :; }
        source "$1/installers/macos/lib/detection.sh"
        get_apple_silicon_info
        printf "%s|%s|%s|%s\n" "$APPLE_IS_APPLE_SILICON" "$APPLE_IS_INTEL_MAC" "$APPLE_CHIP_VARIANT" "$APPLE_PHYSICAL_CORES"
    ' _ "$ROOT_DIR"
}

check_detect() {
    local label="$1" expected="$2" actual
    actual="$(detect "${@:3}")"
    if [[ "$actual" == "$expected" ]]; then
        pass "$label"
    else
        fail "$label (expected $expected, got $actual)"
    fi
}

check_detect "x86_64 is an Intel Mac with its physical core count" \
    "false|true|intel|6" x86_64 "Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz" 6
check_detect "arm64 is Apple Silicon" \
    "true|false|Pro|10" arm64 "Apple M2 Pro" 10
check_detect "an unknown architecture is neither" \
    "false|false||8" ppc64 "PowerPC" 8
check_detect "an unreadable core count becomes 0" \
    "false|true|intel|0" x86_64 "Intel" ""

tier_for() {
    bash -c 'source "$1/installers/macos/lib/tier-map.sh"; auto_select_tier "$2" "$3"' _ "$ROOT_DIR" "$1" "$2"
}

for ram in 8 16 32 64; do
    tier="$(tier_for "$ram" intel)"
    if [[ "$tier" == "0" ]]; then
        pass "Intel Mac with ${ram} GB gets tier 0"
    else
        fail "Intel Mac with ${ram} GB should get tier 0 (got $tier)"
    fi
done
tier="$(tier_for 16 base)"
if [[ "$tier" == "1" ]]; then
    pass "Apple Silicon with 16 GB still gets tier 1"
else
    fail "Apple Silicon with 16 GB should get tier 1 (got $tier)"
fi

echo "Result: $PASS passed, $FAIL failed"
[[ "$FAIL" -eq 0 ]]
