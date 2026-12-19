#!/usr/bin/env bash
# Intel discrete GPUs: the installer picks the Vulkan device llama-server runs
# the model on and sizes the tier from the memory that device has, not the sum
# of every card (docker-compose.intel.yml runs with LLAMA_ARG_SPLIT_MODE=none).
# An iGPU that enumerates first is skipped; an owner-set LLAMA_ARG_DEVICE and
# an owner-chosen split are kept.
#
# Fixtures are mock /sys trees: each cardN/device is a symlink to a PCI device
# directory, as in sysfs, with a render node so it counts as a Vulkan GPU.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fail() { printf '[FAIL] %s\n' "$*" >&2; exit 1; }
pass() { printf '[PASS] %s\n' "$*"; }

# make_card SYS CARD PCI_SLOT VENDOR DEVICE_ID RENDER_MINOR
make_card() {
    local sys="$1" card="$2" slot="$3" vendor="$4" device="$5" minor="$6"
    local dev="$sys/devices/$slot"
    mkdir -p "$dev/drm/renderD$minor" "$sys/class/drm/$card"
    printf '%s\n' "$vendor" > "$dev/vendor"
    printf '%s\n' "$device" > "$dev/device"
    ln -s "$dev" "$sys/class/drm/$card/device"
}

# Arrow Lake iGPU + one Arc B580.
igpu_one="$tmp/igpu_one"
make_card "$igpu_one" card0 0000:00:02.0 0x8086 0x7d67 128
make_card "$igpu_one" card1 0000:03:00.0 0x8086 0xe20b 129

# Two Arc Pro B70, no iGPU.
two="$tmp/two"
make_card "$two" card0 0000:04:00.0 0x8086 0xe223 128
make_card "$two" card1 0000:08:00.0 0x8086 0xe223 129

# Arrow Lake iGPU + two Arc Pro B70 (the validated host), with the DRM card
# numbers out of PCI order to prove the Vulkan index follows PCI order.
igpu_two="$tmp/igpu_two"
make_card "$igpu_two" card0 0000:00:02.0 0x8086 0x7d67 128
make_card "$igpu_two" card2 0000:04:00.0 0x8086 0xe223 130
make_card "$igpu_two" card1 0000:08:00.0 0x8086 0xe223 129

# Mixed-size discrete cards: a 12 GB B580 beside two 32 GB B70s.
mixed_three="$tmp/mixed_three"
make_card "$mixed_three" card0 0000:03:00.0 0x8086 0xe20b 128
make_card "$mixed_three" card1 0000:04:00.0 0x8086 0xe223 129
make_card "$mixed_three" card2 0000:08:00.0 0x8086 0xe223 130

# A770 with i915's lmem_total_bytes (16 GB) next to an iGPU.
a770="$tmp/a770"
make_card "$a770" card0 0000:00:02.0 0x8086 0xa780 128
make_card "$a770" card1 0000:03:00.0 0x8086 0x56a0 129
printf '%s\n' "$(( 16 * 1024 * 1024 * 1024 ))" > "$a770/devices/0000:03:00.0/lmem_total_bytes"

selection() (
    local sys="$1"; shift
    export ODS_DRM_SYS="$sys/class/drm" INSTALL_DIR="" LLAMA_ARG_DEVICE="" LLAMA_ARG_SPLIT_MODE=""
    for setting in "$@"; do export "${setting?}"; done
    # shellcheck source=../installers/lib/intel-gpu.sh
    . "$ROOT/installers/lib/intel-gpu.sh"
    intel_gpu_selection
)

expect() {
    local label="$1" want="$2" got="$3"
    [[ "$got" == "$want" ]] || fail "$label: expected '$want', got '$got'"
    pass "$label"
}

expect "iGPU + B580: model runs on the B580 (Vulkan1), sized 12 GB" \
    "Vulkan1|12288|12288|1|" "$(selection "$igpu_one")"
expect "two B70: one card of capacity, not the 64 GB sum" \
    "Vulkan0|32768|65536|2|" "$(selection "$two")"
expect "iGPU + two B70: skip the iGPU, follow PCI order" \
    "Vulkan1|32768|65536|2|" "$(selection "$igpu_two")"
expect "owner LLAMA_ARG_DEVICE=Vulkan2 is kept and sized as that card" \
    "Vulkan2|32768|65536|2|" "$(selection "$igpu_two" LLAMA_ARG_DEVICE=Vulkan2)"
expect "owner split across both cards sizes the tier from both" \
    "Vulkan1,Vulkan2|65536|65536|2|" "$(selection "$igpu_two" LLAMA_ARG_SPLIT_MODE=layer)"
expect "mixed sizes: the first discrete card sizes the tier by default" \
    "Vulkan0|12288|77824|3|" "$(selection "$mixed_three")"
expect "mixed sizes: a split on one named card does not sum the others" \
    "Vulkan0|12288|77824|3|" "$(selection "$mixed_three" LLAMA_ARG_DEVICE=Vulkan0 LLAMA_ARG_SPLIT_MODE=layer)"
expect "mixed sizes: a split sums only the named subset" \
    "Vulkan0,Vulkan2|45056|77824|3|" "$(selection "$mixed_three" LLAMA_ARG_DEVICE=Vulkan0,Vulkan2 LLAMA_ARG_SPLIT_MODE=row)"
expect "mixed sizes: no split uses the first named card in list order" \
    "Vulkan2,Vulkan0|32768|77824|3|" "$(selection "$mixed_three" LLAMA_ARG_DEVICE=Vulkan2,Vulkan0)"
expect "mixed sizes: a split with no named device selects every discrete card" \
    "Vulkan0,Vulkan1,Vulkan2|77824|77824|3|" "$(selection "$mixed_three" LLAMA_ARG_SPLIT_MODE=layer)"
expect "i915 lmem_total_bytes gives the A770's size" \
    "Vulkan1|16384|16384|1|" "$(selection "$a770")"

got="$(selection "$igpu_two" LLAMA_ARG_DEVICE=Vulkan0)"
[[ "$got" == "Vulkan0|32768|65536|2|LLAMA_ARG_DEVICE=Vulkan0 is not an Intel discrete GPU"* ]] \
    || fail "an owner device on the iGPU must be kept and explained, got '$got'"
pass "owner LLAMA_ARG_DEVICE on the iGPU is kept, sized from the first discrete card, with a note"

envfile="$tmp/env"
printf 'LLAMA_ARG_DEVICE=Vulkan2\nLLAMA_ARG_SPLIT_MODE=none\n' > "$envfile"
expect "an existing install's .env LLAMA_ARG_DEVICE is read" \
    "Vulkan2|32768|65536|2|" "$(selection "$igpu_two" ODS_ENV_FILE="$envfile")"

igpu_only="$tmp/igpu_only"
make_card "$igpu_only" card0 0000:00:02.0 0x8086 0x7d67 128
if selection "$igpu_only" >/dev/null; then fail "an iGPU alone must not select Intel discrete"; fi
pass "an iGPU alone is not an Intel discrete GPU"

# Installer-local detection uses the same selection.
detect() (
    export ODS_DRM_SYS="$1/class/drm" INSTALL_DIR="" LLAMA_ARG_DEVICE="" LLAMA_ARG_SPLIT_MODE=""
    log() { :; }; warn() { :; }; ai() { :; }; ai_ok() { :; }; ai_warn() { :; }; ai_bad() { :; }
    lspci() { :; }
    nvidia-smi() { return 1; }
    SCRIPT_DIR="$ROOT"
    # shellcheck source=../installers/lib/detection.sh
    . "$ROOT/installers/lib/detection.sh"
    detect_gpu >/dev/null
    printf '%s|%s|%s|%s|%s\n' "$GPU_BACKEND" "$GPU_COUNT" "$GPU_VRAM" "$GPU_DEVICE_ID" "${INTEL_LLAMA_ARG_DEVICE:-}"
)
expect "detect_gpu: iGPU + two B70 → intel, 2 cards, 32 GB for the model, Vulkan1" \
    "intel|2|32768|0xe223|Vulkan1" "$(detect "$igpu_two")"

# The capability profile (tier source) reports the model's memory.
profile() (
    export ODS_DRM_SYS="$1/class/drm" INSTALL_DIR="" LLAMA_ARG_DEVICE="" LLAMA_ARG_SPLIT_MODE=""
    "$ROOT/scripts/detect-hardware.sh" --json-compact \
        | python3 -c 'import json,sys; g=json.load(sys.stdin)["gpu"]; print("|".join(str(g[k]) for k in ("type", "count", "vram_mb")))'
)
if command -v nvidia-smi >/dev/null 2>&1 || [[ "$(uname -s)" != "Linux" ]]; then
    printf '[SKIP] detect-hardware.sh fixture (another GPU path takes precedence on this host)\n'
else
    expect "detect-hardware.sh: two B70 report one card (32 GB) to the tier classifier" \
        "intel|2|32768" "$(profile "$two")"
fi

# The tier comes from the classifier on that memory: one 32 GB card is T3,
# where the old 64 GB sum made it T4.
if command -v nvidia-smi >/dev/null 2>&1 || [[ "$(uname -s)" != "Linux" ]]; then
    printf "[SKIP] capability profile fixture (another GPU path takes precedence on this host)\n"
else
    got="$(export ODS_DRM_SYS="$two/class/drm" INSTALL_DIR="" LLAMA_ARG_DEVICE="" LLAMA_ARG_SPLIT_MODE=""
        "$ROOT/scripts/build-capability-profile.sh" --output "$tmp/profile.json" --env \
        | grep -E "^CAP_(LLM_BACKEND|GPU_VRAM_MB|RECOMMENDED_TIER)=" | sort | tr -d "\"" | paste -sd " " -)"
    expect "two B70 classify as T3 (32 GB per card), not T4" \
        "CAP_GPU_VRAM_MB=32768 CAP_LLM_BACKEND=intel CAP_RECOMMENDED_TIER=T3" "$got"
fi
