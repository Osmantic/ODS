#!/usr/bin/env bash
# The preflight engine treats the Intel (Vulkan) and SYCL backends as known GPU
# backends: a pass with detected VRAM, a VRAM warning otherwise, and never
# "Unknown backend".
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/scripts/preflight-engine.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
touch "$tmp/docker-compose.base.yml"

run_case() {
    local label="$1" backend="$2" tier="$3" name="$4" vram="$5" status="$6" text="$7"
    bash "$ENGINE" --report "$tmp/report.json" --tier "$tier" --ram-gb 64 --disk-gb 500 \
        --gpu-backend "$backend" --gpu-vram-mb "$vram" --gpu-name "$name" \
        --platform-id linux --compose-overlays docker-compose.base.yml \
        --script-dir "$tmp" >/dev/null
    python3 - "$tmp/report.json" "$status" "$text" <<'PY'
import json
import sys

report_path, status, text = sys.argv[1:]
checks = json.load(open(report_path))["checks"]
gpu = [c for c in checks if c["id"] in {"gpu-vram", "gpu-backend"}]
assert len(gpu) == 1, gpu
assert gpu[0]["status"] == status, gpu
assert text in gpu[0]["message"], gpu
assert not any("Unknown backend" in c["message"] for c in checks), checks
PY
    printf 'PASS: %s\n' "$label"
}

run_case 'Intel Battlemage with VRAM passes' intel 4 'Intel Arc Pro B70 x 2' 65536 pass 'Intel backend selected'
run_case 'SYCL backend with VRAM passes' sycl 3 'Intel Arc A770' 16384 pass 'Intel backend selected'
run_case 'Intel with no VRAM warns' intel 2 None 0 warn 'no Intel Arc GPU VRAM'
run_case 'Intel below the tier VRAM floor warns' intel 2 'Intel Arc B570' 9728 warn 'below recommended floor'
