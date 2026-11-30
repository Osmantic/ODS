#!/usr/bin/env bash
# The low-RAM warning must fit WSL (#8550).
#
# On the Windows WSL Portal, the RAM the installer sees is WSL's share of the
# PC's memory (half of it by default), not the PC's total. A 16 GB PC shows
# about 7 GB, and "increase memory to at least 16GB" sends its owner to buy
# RAM they already have. On WSL the warning names WSL's share and the two
# real fixes: fewer services (Core Only) or more memory for WSL in .wslconfig.
# Linux keeps its wording.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
touch "$tmp/docker-compose.base.yml"

PASS=0
FAIL=0
pass() { echo "[PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "[FAIL] $1"; FAIL=$((FAIL + 1)); }

# Prints "status|message|action" of the engine's memory check.
memory_check() {
    local platform="$1" ram="$2"
    bash "$ROOT/scripts/preflight-engine.sh" --report "$tmp/report.json" --tier 1 \
        --ram-gb "$ram" --disk-gb 200 --gpu-backend nvidia --gpu-vram-mb 8192 \
        --gpu-name "RTX 4060" --platform-id "$platform" \
        --compose-overlays docker-compose.base.yml --script-dir "$tmp" --env >/dev/null
    python3 - "$tmp/report.json" <<'PY'
import json
import sys

for check in json.load(open(sys.argv[1], encoding="utf-8"))["checks"]:
    if check["id"] == "memory":
        print(f'{check["status"]}|{check["message"]}|{check["action"]}')
PY
}

wsl="$(memory_check wsl 7)"
case "$wsl" in warn\|*) pass "WSL below the tier's RAM still warns" ;; *) fail "WSL low RAM: $wsl" ;; esac
case "$wsl" in *"WSL's share"*) pass "WSL warning says the figure is WSL's share" ;; *) fail "no WSL share: $wsl" ;; esac
case "$wsl" in *"Core Only"*) pass "WSL warning offers Core Only" ;; *) fail "no Core Only: $wsl" ;; esac
case "$wsl" in *".wslconfig"*"wsl --shutdown"*) pass "WSL warning explains raising WSL memory" ;; *) fail "no .wslconfig steps: $wsl" ;; esac
case "$wsl" in *"increase memory to at least"*) fail "WSL still says to add RAM: $wsl" ;; *) pass "WSL warning does not send the owner to buy RAM" ;; esac

linux="$(memory_check linux 7)"
if [[ "$linux" == "warn|RAM 7GB is below tier 1 recommendation (16GB).|Use a lower tier or increase memory to at least 16GB." ]]; then
    pass "Linux keeps its wording"
else
    fail "Linux wording changed: $linux"
fi

enough="$(memory_check wsl 16)"
if [[ "$enough" == pass\|* && "$enough" != *".wslconfig"* ]]; then
    pass "WSL with enough RAM passes without advice"
else
    fail "WSL 16 GB: $enough"
fi

echo "Passed: $PASS  Failed: $FAIL"
[[ $FAIL -eq 0 ]]
