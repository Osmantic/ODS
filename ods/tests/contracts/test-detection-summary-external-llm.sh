#!/usr/bin/env bash
# Phase 02's configuration summary must run for every install mode.
#
# An apostrophe inside a double-quoted ${VAR:-default} opens a single quote in
# bash. Two such defaults in the summary paired up and swallowed the code
# between them: interactive installs with an external LLM aborted with
# "bad substitution", and non-interactive installs lost the "Configuration"
# line. This runs the real summary block with stubbed output helpers.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PHASE="$ROOT_DIR/installers/phases/02-detection.sh"

fail() { echo "[FAIL] $*" >&2; exit 1; }
pass() { echo "[PASS] $*"; }

start='if [[ "$INTERACTIVE" == "true" ]]; then'
[[ "$(grep -cxF "$start" "$PHASE")" == 1 ]] || fail "phase 02 summary block start not found exactly once"
summary_block="$(awk -v start="$start" '$0 == start {p=1} p {print} p && /^fi$/ {exit}' "$PHASE")"
[[ "$summary_block" == *'success "Configuration: Tier $TIER ($TIER_NAME)"'* ]] \
    || fail "phase 02 summary block does not reach the non-interactive branch"

# Usage: summary true|false EXTERNAL_LLM_URL EXTERNAL_LLM_MODEL
summary() (
    show_hardware_summary() { echo "HARDWARE: $1"; }
    show_tier_recommendation() { echo "RECOMMEND: $1 | $2 | $3"; }
    success() { echo "SUCCESS: $*"; }
    log() { echo "LOG: $*"; }
    ai() { echo "AI: $*"; }
    ods_native_llm_requested() { return 1; }
    ods_format_vram_mib() { echo "0 GB"; }
    INTERACTIVE="$1" EXTERNAL_LLM_URL="$2" EXTERNAL_LLM_MODEL="$3"
    TIER=2 TIER_NAME=Prosumer LLM_MODEL=qwen3.5-9b MAX_CONTEXT=32768
    GPU_NAME=gpu GPU_VRAM=0 CPU_INFO=cpu DISK_AVAIL=100 RAM_IS_WSL=false
    _ram_display=64 _host_ram_display=64
    eval "$summary_block"
)

run() {
    local out
    out="$(summary "$@" 2>&1)" || fail "summary aborted (interactive=$1 url=$2 model=$3): $out"
    printf '%s' "$out"
}

out="$(run true http://localhost:13305 '')"
[[ "$out" == *'RECOMMEND: 2 | the API default (API) | depends on the API'* ]] \
    || fail "interactive external LLM without a model name: $out"
pass "interactive install with an external LLM and no model name"

out="$(run true http://localhost:13305 Qwen3.8-27B-GGUF)"
[[ "$out" == *'RECOMMEND: 2 | Qwen3.8-27B-GGUF (API) | depends on the API'* ]] \
    || fail "interactive external LLM with a model name: $out"
pass "interactive install with an external LLM model"

out="$(run true '' '')"
[[ "$out" == *'RECOMMEND: 2 | qwen3.5-9b | benchmark after first launch'* ]] \
    || fail "interactive local model: $out"
pass "interactive install with a local model"

out="$(run false http://localhost:13305 '')"
[[ "$out" == *'SUCCESS: Configuration: Tier 2 (Prosumer)'* ]] || fail "non-interactive external: no configuration line: $out"
[[ "$out" == *'LOG:   Model: the API default, served by http://localhost:13305'* ]] \
    || fail "non-interactive external: no model line: $out"
pass "non-interactive install with an external LLM"

out="$(run false '' '')"
[[ "$out" == *'SUCCESS: Configuration: Tier 2 (Prosumer)'* ]] || fail "non-interactive local: no configuration line: $out"
[[ "$out" == *'LOG:   Model: qwen3.5-9b'* && "$out" == *'LOG:   Context: 32768 tokens'* ]] \
    || fail "non-interactive local: model or context line missing: $out"
pass "non-interactive install with a local model"

echo "detection summary (external LLM): all checks passed"
