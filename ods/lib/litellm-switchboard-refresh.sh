#!/usr/bin/env bash
# Re-render config/litellm/switchboard.yaml for a target ODS_MODE.
#
# LiteLLM's select-config.sh mounts the same switchboard.yaml for local and
# hybrid. Only a hybrid render carries the cloud routes and the local -> cloud
# fallback, so a mode switch must re-render it before LiteLLM restarts:
# hybrid -> local drops the fallback, local -> hybrid installs it. The file's
# content depends only on the mode, so no other installation input is needed.
#
# Sourced by ods-cli (cmd_mode) and scripts/mode-switch.sh. Callers run it
# before writing ODS_MODE and stop on failure, so a failed refresh leaves the
# previous mode and its matching switchboard in place.
ods_refresh_litellm_switchboard() {
    local root="$1" env_file="$2" mode="$3" switchboard renderer
    # Cloud mode never selects the switchboard (select-config.sh).
    [[ "$mode" == "cloud" ]] && return 0
    switchboard=$(grep -m1 "^ODS_MODEL_SWITCHBOARD=" "$env_file" 2>/dev/null | cut -d= -f2- | tr -d '"\047\r' || true)
    # Bash 3.2 (macOS /bin/bash) lacks case-modifying expansions; use tr.
    switchboard=$(printf '%s' "$switchboard" | tr '[:upper:]' '[:lower:]')
    # Only an enabled switchboard is rendered; observe/legacy installs keep
    # their direct-route configuration (render-runtime-configs.py).
    [[ "$switchboard" == "enabled" ]] || return 0
    renderer="$root/scripts/render-runtime-configs.py"
    if [[ ! -f "$renderer" ]]; then
        printf '%s\n' "Cannot refresh the LiteLLM switchboard: $renderer is missing." >&2
        return 1
    fi
    if ! "${ODS_PYTHON_CMD:-python3}" "$renderer" \
            --surface litellm-switchboard \
            --switchboard-mode enabled \
            --ods-mode "$mode" \
            --output-root "$root" \
            --write >/dev/null; then
        printf '%s\n' "Could not render the LiteLLM switchboard for $mode mode." >&2
        return 1
    fi
}
