#!/usr/bin/env bash
# ============================================================================
# ODS Installer — Intel discrete GPU (Arc Alchemist / Battlemage) selection
# ============================================================================
# Part of: installers/lib/
# Purpose: One answer, shared by scripts/detect-hardware.sh (capability
#          profile and tier), installers/lib/detection.sh (installer-local
#          detection) and installers/phases/06-directories.sh (.env), to:
#            - which Vulkan device llama-server runs the model on, and
#            - how much GPU memory that model can use.
#
# Provides: intel_vram_mb_for(), intel_gpu_cards(), intel_gpu_selection(),
#           intel_owner_setting()
#
# docker-compose.intel.yml runs llama.cpp's Vulkan build with
# LLAMA_ARG_SPLIT_MODE=none unless the owner chooses a split, so one card runs
# the whole model: the tier is sized from that card, not the sum of all cards.
#
# Vulkan device order: Mesa enumerates DRM GPUs in PCI order, so on a host
# whose GPUs are all Intel (an iGPU plus Arc cards) VulkanN is the Nth GPU with
# a render node by PCI address, and an iGPU at 0000:00:02.0 is Vulkan0. Hosts
# that mix GPU vendors may order Vulkan devices by driver instead; set
# LLAMA_ARG_DEVICE in .env there (confirm with `llama-server --list-devices`).
#
# Fixtures: ODS_DRM_SYS points every function at a fake /sys/class/drm.
# Bash 3.2 compatible (no associative arrays or mapfile).
# ============================================================================

# Discrete Intel device IDs: Alchemist 0x56a0-0x56cf, DG2 0x5690-0x569f,
# Battlemage 0xe2xx. Integrated GPUs (0x7dxx Arrow Lake, 0xa7xx, ...) do not match.
_INTEL_DISCRETE_RE='^0x(56[a-c][0-9a-f]|569[0-9a-f]|e2[0-9a-f][0-9a-f])$'

# VRAM in MiB for a discrete card: lmem_total_bytes (i915), else the size Intel
# publishes for the SKU (the xe driver exposes neither, and the PCI BAR
# overstates it). 0 when the SKU ships in more than one size.
intel_vram_mb_for() {
    local card_dir="$1" device bytes
    device=$(cat "$card_dir/device" 2>/dev/null) || device=""
    bytes=$(cat "$card_dir/lmem_total_bytes" 2>/dev/null) || bytes=0
    [[ "$bytes" =~ ^[0-9]+$ ]] || bytes=0
    if [[ "$bytes" -gt 0 ]]; then
        echo $(( bytes / 1048576 ))
        return 0
    fi
    case "$device" in
        0xe222|0xe223) echo 32768 ;;  # Arc Pro B65 / B70
        0xe211)        echo 24576 ;;  # Arc Pro B60
        0xe212)        echo 16384 ;;  # Arc Pro B50
        0xe20b)        echo 12288 ;;  # Arc B580
        0xe20c)        echo 10240 ;;  # Arc B570
        0x56a1)        echo 8192 ;;   # Arc A750
        0x56a5)        echo 6144 ;;   # Arc A380
        0x56a6)        echo 4096 ;;   # Arc A310
        *)             echo 0 ;;
    esac
}

# One line per GPU with a render node, in PCI order:
#   <vulkan index>|<pci slot>|<device id>|<discrete: 1/0>|<vram MiB, 0 unless discrete>
intel_gpu_cards() {
    local drm_sys="${ODS_DRM_SYS:-/sys/class/drm}" card_dir slot vendor device
    local rows="" line idx=0
    for card_dir in "$drm_sys"/card*/device; do
        [[ -d "$card_dir" ]] || continue
        ls "$card_dir"/drm/renderD* >/dev/null 2>&1 || continue
        # The PCI address (device is a symlink into /sys/devices); a tree
        # without one falls back to the card number, zero-padded to sort.
        slot=$(basename "$(cd "$card_dir" 2>/dev/null && pwd -P)")
        if [[ ! "$slot" =~ ^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]$ ]]; then
            slot=$(basename "$(dirname "$card_dir")")
            slot=$(printf "card%05d" "${slot#card}")
        fi
        rows="${rows}${slot}|${card_dir}"$'\n'
    done
    [[ -n "$rows" ]] || return 1
    while IFS='|' read -r slot card_dir; do
        [[ -n "$slot" ]] || continue
        vendor=$(cat "$card_dir/vendor" 2>/dev/null) || vendor=""
        device=$(cat "$card_dir/device" 2>/dev/null) || device=""
        if [[ "$vendor" == "0x8086" && "$device" =~ $_INTEL_DISCRETE_RE ]]; then
            line="${idx}|${slot}|${device}|1|$(intel_vram_mb_for "$card_dir")"
        else
            line="${idx}|${slot}|${device}|0|0"
        fi
        echo "$line"
        idx=$((idx + 1))
    done <<EOF
$(printf '%s' "$rows" | sort -t'|' -k1,1)
EOF
}

# An owner setting from the environment, else from the install's .env
# (ODS_ENV_FILE, or INSTALL_DIR/.env). Read as text, never sourced.
intel_owner_setting() {
    local key="$1" value="${!1:-}" env_file="${ODS_ENV_FILE:-${INSTALL_DIR:+$INSTALL_DIR/.env}}"
    if [[ -z "$value" && -n "$env_file" && -r "$env_file" ]]; then
        value=$(grep -E "^${key}=" "$env_file" 2>/dev/null | tail -1 | cut -d= -f2-)
        value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    fi
    [[ "$value" =~ ^[A-Za-z0-9_,.:-]*$ ]] || value=""
    echo "$value"
}

# Prints: <device>|<model vram MiB>|<total discrete vram MiB>|<discrete count>|<note>
#   device: the owner's LLAMA_ARG_DEVICE; for an owner-chosen split with no
#     owner device, every discrete card as a comma-separated Vulkan list;
#     otherwise Vulkan<index of the first discrete card>
#   model vram: the runtime-selected card's memory, or the selected cards'
#     memory when LLAMA_ARG_SPLIT_MODE is layer or row
#   note: empty, or why the owner's device was not used for sizing
# Returns 1 when there is no Intel discrete GPU.
intel_gpu_selection() {
    local cards owner_device split idx slot device discrete mb
    local count=0 total=0 first_idx="" first_mb=0 largest_mb=0 note=""
    local all_selected="" owner_selected_mb=0 owner_first_mb="" owner_selected_count=0
    cards=$(intel_gpu_cards) || return 1
    owner_device=$(intel_owner_setting LLAMA_ARG_DEVICE)
    split=$(intel_owner_setting LLAMA_ARG_SPLIT_MODE)
    split=$(printf '%s' "$split" | tr '[:upper:]' '[:lower:]')
    while IFS='|' read -r idx slot device discrete mb; do
        [[ "$discrete" == "1" ]] || continue
        count=$((count + 1))
        total=$((total + mb))
        [[ "$mb" -gt "$largest_mb" ]] && largest_mb=$mb
        if [[ -z "$first_idx" ]]; then first_idx=$idx; first_mb=$mb; fi
        if [[ -n "$all_selected" ]]; then all_selected="${all_selected},"; fi
        all_selected="${all_selected}Vulkan${idx}"
        case ",${owner_device}," in
            *",Vulkan${idx},"*)
                owner_selected_mb=$((owner_selected_mb + mb))
                owner_selected_count=$((owner_selected_count + 1))
                ;;
        esac
    done <<EOF
$cards
EOF
    [[ $count -gt 0 ]] || return 1

    if [[ -n "$owner_device" && $owner_selected_count -gt 0 ]]; then
        local token
        for token in ${owner_device//,/ }; do
            while IFS='|' read -r idx slot device discrete mb; do
                if [[ "$discrete" == "1" && "$token" == "Vulkan${idx}" ]]; then
                    owner_first_mb=$mb
                    break 2
                fi
            done <<< "$cards"
        done
    fi

    local selected="Vulkan${first_idx}" model_mb=$first_mb
    if [[ -n "$owner_device" ]]; then
        selected="$owner_device"
        if [[ $owner_selected_count -gt 0 ]]; then
            case "$split" in
                layer|row) model_mb=$owner_selected_mb ;;
                *) model_mb=$owner_first_mb ;;
            esac
        else
            note="LLAMA_ARG_DEVICE=${owner_device} is not an Intel discrete GPU in Vulkan order; sizing from Vulkan${first_idx}"
        fi
    else
        case "$split" in
            layer|row)
                selected="$all_selected"
                model_mb=$total
                ;;
        esac
    fi
    echo "${selected}|${model_mb}|${total}|${count}|${note}"
}
