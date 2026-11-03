#!/bin/bash
# ============================================================================
# ODS macOS Installer -- Constants
# ============================================================================
# Part of: installers/macos/lib/
# Purpose: Version, paths, colors, configuration defaults
#
# Canonical source: installers/lib/constants.sh (keep VERSION in sync)
#
# Modder notes:
#   Change ODS_VERSION for custom builds. Must match constants.sh VERSION.
# ============================================================================

ODS_VERSION="3.0.0"
# The ODS community Discord, where a failed install points people. Keep in
# sync with installers/lib/constants.sh (tests/test-help-links.sh checks).
ODS_HELP_DISCORD_URL="https://discord.gg/4ntNp9MAwC"

# Install location - use shared path resolution if available.
# constants.sh lives at two different depths depending on layout:
#   source tree: ods/installers/macos/lib/constants.sh
#   installed  : <install>/lib/constants.sh
# so try both relative locations for path-utils.sh and pick whichever exists.
_constants_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_path_utils=""
for _candidate in \
    "${_constants_dir}/../../lib/path-utils.sh" \
    "${_constants_dir}/../installers/lib/path-utils.sh"; do
    if [[ -f "$_candidate" ]]; then
        _path_utils="$_candidate"
        break
    fi
done
if [[ -n "$_path_utils" ]]; then
    . "$_path_utils"
    ODS_INSTALL_DIR="$(resolve_install_dir)"
else
    # Fallback to legacy behavior
    ODS_INSTALL_DIR="${ODS_HOME:-$HOME/ods}"
fi
unset _constants_dir _path_utils _candidate

# Logging
# /tmp is shared by every account on this Mac. Another account, or one earlier
# `sudo ods ...`, can own this path or leave a symlink there; appending to it
# would then abort every command under `set -e`, or write through the link.
# Keep the shared name while it is this user's own file, else log privately.
macos_private_log_file() {
    local path="$1"
    if [[ -L "$path" ]] || { [[ -e "$path" ]] && [[ ! -f "$path" || ! -O "$path" || ! -w "$path" ]]; }; then
        mktemp "${TMPDIR:-/tmp}/ods-install-macos.XXXXXX"
        return
    fi
    printf '%s\n' "$path"
}
ODS_LOG_FILE="$(macos_private_log_file /tmp/ods-install-macos.log)"

# Native llama-server paths (Metal acceleration on Apple Silicon)
LLAMA_SERVER_DIR="${ODS_INSTALL_DIR}/bin"
LLAMA_SERVER_BIN="${LLAMA_SERVER_DIR}/llama-server"
LLAMA_SERVER_PID_FILE="${ODS_INSTALL_DIR}/data/.llama-server.pid"
LLAMA_SERVER_LOG="$HOME/Library/Logs/ODS/llama-server.log"
LLM_BRIDGE_PLIST_LABEL="com.ods.llm-bridge"
LLM_BRIDGE_PLIST="$HOME/Library/LaunchAgents/${LLM_BRIDGE_PLIST_LABEL}.plist"
LLM_BRIDGE_LOG="$HOME/Library/Logs/ODS/ods-llm-bridge.log"
HOST_AGENT_BRIDGE_PLIST_LABEL="com.ods.host-agent-bridge"
HOST_AGENT_BRIDGE_PLIST="$HOME/Library/LaunchAgents/${HOST_AGENT_BRIDGE_PLIST_LABEL}.plist"
HOST_AGENT_BRIDGE_LOG="$HOME/Library/Logs/ODS/ods-host-agent-bridge.log"

# llama.cpp release for macOS Metal build (update when new releases ship).
# Same release as the Linux NVIDIA/CPU images. The asset's SHA-256 is pinned in
# lib/native-runtime-download.sh; a new tag also needs a --help fixture in
# tests/fixtures/llama-server-help/ (tests/test_macos_runtime_llama_args.py).
LLAMA_CPP_RELEASE_TAG="b9014"
# Intel Macs get the x64 CPU build (see macos_llama_asset_sha256).
case "$(uname -m 2>/dev/null)" in x86_64) LLAMA_CPP_MACOS_ARCH="x64" ;; *) LLAMA_CPP_MACOS_ARCH="arm64" ;; esac
LLAMA_CPP_MACOS_ASSET="llama-${LLAMA_CPP_RELEASE_TAG}-bin-macos-${LLAMA_CPP_MACOS_ARCH}.tar.gz"
LLAMA_CPP_MACOS_URL="https://github.com/ggml-org/llama.cpp/releases/download/${LLAMA_CPP_RELEASE_TAG}/${LLAMA_CPP_MACOS_ASSET}"

# OpenCode (host-level AI coding IDE, not a Docker service)
OPENCODE_VERSION="1.18.32"
OPENCODE_DIR="$HOME/.opencode"
OPENCODE_BIN="$HOME/.opencode/bin/opencode"
OPENCODE_CONFIG_DIR="$HOME/.config/opencode"
OPENCODE_PORT=3003
OPENCODE_PLIST_LABEL="com.ods.opencode-web"
OPENCODE_PLIST="$HOME/Library/LaunchAgents/${OPENCODE_PLIST_LABEL}.plist"
# ODS-owned BUN_TMPDIR for the managed service; emptied on every service start.
OPENCODE_BUN_TMPDIR="$HOME/Library/Caches/ODS/opencode-bun-tmp"

# Docker
DOCKER_COMPOSE_CMD="docker compose"
MIN_DOCKER_VERSION="4.20.0"

# Minimum macOS version (Ventura 13.0 for Metal 3)
MIN_MACOS_MAJOR=13

# Timing
INSTALL_START_EPOCH=$(date +%s)

# ============================================================================
# Colors -- green phosphor CRT theme (ANSI)
# ============================================================================
RED='\033[0;31m'
GRN='\033[0;32m'         # Standard green -- body text
BGRN='\033[1;32m'        # Bright green -- emphasis, success, headings
DGRN='\033[2;32m'        # Dim green -- secondary text, lore
MAG='\033[0;35m'         # Magenta -- CRT signal/static accents
BMAG='\033[1;35m'        # Bright magenta -- sequence and finale accents
AMB='\033[0;33m'         # Amber -- warnings, ETA labels
WHT='\033[1;37m'         # White -- key URLs
DIM='\033[2;37m'         # Dim white -- subdued hints, lore
NC='\033[0m'             # Reset
CURSOR='█'               # Block cursor for typing

if [[ -n "${NO_COLOR:-}" || "${TERM:-}" == "dumb" ]]; then
    RED='' GRN='' BGRN='' DGRN='' MAG='' BMAG='' AMB='' WHT='' DIM='' NC=''
fi

# ODS Host Agent
ODS_AGENT_PORT=7710
ODS_AGENT_PLIST_LABEL="com.ods.host-agent"
ODS_AGENT_PLIST="$HOME/Library/LaunchAgents/${ODS_AGENT_PLIST_LABEL}.plist"

macos_normalize_bind_address() {
    local bind_address="${1:-127.0.0.1}"
    bind_address="${bind_address#\"}"
    bind_address="${bind_address%\"}"
    bind_address="${bind_address#\'}"
    bind_address="${bind_address%\'}"
    printf '%s\n' "$bind_address"
}

macos_bind_uses_direct_gateway() {
    local bind_address gateway_address
    bind_address="$(macos_normalize_bind_address "${1:-127.0.0.1}")"
    gateway_address="${2:-}"
    gateway_address="${gateway_address#\"}"
    gateway_address="${gateway_address%\"}"
    gateway_address="${gateway_address#\'}"
    gateway_address="${gateway_address%\'}"
    case "$bind_address" in
        0.0.0.0|::) return 0 ;;
    esac
    [[ -n "$gateway_address" && "$bind_address" == "$gateway_address" ]]
}

macos_bind_probe_host() {
    local bind_address
    bind_address="$(macos_normalize_bind_address "${1:-127.0.0.1}")"
    case "$bind_address" in
        0.0.0.0) printf '127.0.0.1\n' ;;
        ::) printf '[::1]\n' ;;
        ::1) printf '[::1]\n' ;;
        *) printf '%s\n' "$bind_address" ;;
    esac
}

macos_normalize_agent_bind() {
    local bind_address
    bind_address="$(macos_normalize_bind_address "${1:-127.0.0.1}")"
    [[ "$bind_address" == "::" ]] && bind_address="0.0.0.0"
    printf '%s\n' "$bind_address"
}
