#!/bin/bash
# ============================================================================
# ODS Installer — UI (CRT Theme)
# ============================================================================
# Part of: installers/lib/
# Purpose: All CRT terminal UI functions — typing effects, spinners, phase
#          screens, boot splash, lore messages, hardware/tier display boxes,
#          install menu, success card
#
# Expects: GRN, BGRN, DGRN, MAG, BMAG, AMB, WHT, NC, CURSOR, LOG_FILE, VERSION,
#           INTERACTIVE, DRY_RUN, DOCKER_CMD (at call time), install_elapsed()
# Provides: type_line(), type_line_dramatic(), static_line(), bootline(),
#           ai(), ai_ok(), ai_warn(), ai_bad(), signal(), chapter(),
#           show_phase(), show_stranger_boot(), LORE_MESSAGES[], spin_task(),
#           download_part_bytes(), format_download_progress(),
#           report_active_download_preserved(), cancel_active_download(),
#           pull_with_progress(), check_service(), show_hardware_summary(),
#           show_tier_recommendation(), show_install_menu(), show_success_card()
#
# Modder notes:
#   Change the CRT theme, boot splash, lore messages, or spinner style here.
#   Dead code removed: subline() and progress_bar() were never called.
# ============================================================================

DIVIDER="──────────────────────────────────────────────────────────────────────────────"

# Resolve presentation separately from install interactivity. The cinematic UI
# is for a human at a real terminal; pipes, CI, GUI front ends, and unattended installs
# get stable one-line output with no cursor motion or screen clearing.
ods_ui_cinematic() {
  case "${ODS_UI_MODE:-auto}" in
    cinematic)
      [[ "${INTERACTIVE:-false}" == "true" \
        && -z "${NO_COLOR:-}" \
        && -z "${ODS_INSTALLER_GUI:-}" ]]
      ;;
    plain) return 1 ;;
    auto|"")
      [[ "${INTERACTIVE:-false}" == "true" \
        && -t 1 \
        && "${TERM:-}" != "dumb" \
        && -z "${CI:-}" \
        && -z "${NO_COLOR:-}" \
        && -z "${ODS_INSTALLER_GUI:-}" ]]
      ;;
    *) return 1 ;;
  esac
}

ods_apply_presentation_mode() {
  if ! ods_ui_cinematic; then
    RED='' GRN='' BGRN='' DGRN='' MAG='' BMAG='' AMB='' WHT='' DIM='' NC=''
  fi
}

# Typing effect with block cursor
type_line() {
  local s="$1"
  local color="${2:-$GRN}"
  local delay="${3:-0.035}"
  if ! ods_ui_cinematic; then
    printf '%b%s%b\n' "$color" "$s" "$NC"
    return
  fi
  printf '%b' "$color"
  local i
  for ((i=0; i<${#s}; i++)); do
    printf "%s" "${s:$i:1}"
    if (( i < ${#s} - 1 )); then
      printf "%s" "${CURSOR}"
      sleep "$delay"
      printf "\b"
    else
      sleep "$delay"
    fi
  done
  printf '%b\n' "$NC"
}

# Dramatic typing — dots then text
type_line_dramatic() {
  local s="$1"
  local color="${2:-$GRN}"
  local delay="${3:-0.05}"
  if ! ods_ui_cinematic; then
    printf '%b%s%b\n' "$color" "$s" "$NC"
    return
  fi
  for dot in '.' '..' '...'; do
    printf "\r%s" "$dot"
    sleep 0.15
  done
  printf "\r   \r"
  printf '%b' "$color"
  local i
  for ((i=0; i<${#s}; i++)); do
    printf "%s" "${s:$i:1}"
    if (( i < ${#s} - 1 )); then
      printf "%s" "${CURSOR}"
      sleep "$delay"
      printf "\b"
    else
      sleep "$delay"
    fi
  done
  printf '%b\n' "$NC"
}

# Static noise transition line
static_line() {
  if ! ods_ui_cinematic; then return; fi
  local chars='░▒▓█'
  local width=63
  local i
  printf "  %b" "$MAG"
  for ((i=0; i<width; i++)); do
    printf "%s" "${chars:RANDOM%4:1}"
  done
  printf "%b\n" "$NC"
  sleep 0.3
}

bootline() { echo -e "${GRN}${DIVIDER}${NC}"; }

# "AI narrator" voice
ai()       { echo -e "  ${GRN}▸${NC} $1" | tee -a "$LOG_FILE"; }
ai_ok()    { echo -e "  ${BGRN}✓${NC} $1" | tee -a "$LOG_FILE"; }
ai_warn()  { echo -e "  ${AMB}⚠${NC} $1" | tee -a "$LOG_FILE"; }
ai_bad()   { echo -e "  ${RED}✗${NC} $1" | tee -a "$LOG_FILE"; }

# One-shot operational status. Cinematic terminals may overwrite an active
# spinner line; plain/CI/GUI output always receives a fresh control-code-free line.
ui_status_line() {
  local kind="$1" message="$2"
  local color marker label
  case "$kind" in
    ok)    color="$BGRN"; marker='✓'; label='OK' ;;
    warn)  color="$AMB";  marker='⚠'; label='WARN' ;;
    error) color="$RED";  marker='✗'; label='ERROR' ;;
    *)     color="$GRN";  marker='>'; label='INFO' ;;
  esac
  if ods_ui_cinematic; then
    printf '\r\033[K  %b%s%b %-60s\n' "$color" "$marker" "$NC" "$message"
  else
    printf '  [%s] %s\n' "$label" "$message"
  fi
}

# Little signal flourish (tasteful)
signal()   { echo -e "  ${GRN}░▒▓█▓▒░${NC} $1" | tee -a "$LOG_FILE"; }

# Consistent section header
chapter() {
  local title="$1"
  echo ""
  bootline
  echo -e "${BGRN}${title}${NC}"
  bootline
}

# Phase screen
show_phase() {
  local phase=$1 total=$2 name=$3 estimate=$4
  local ts
  ts=$(date '+%H:%M:%S')
  echo ""
  bootline
  echo -e "${BMAG}ODSGATE SEQUENCE [${ts}]${NC}  ${BGRN}PHASE ${phase}/${total} — ${name}${NC}"
  [[ -n "$estimate" ]] && echo -e "${AMB}EST. TIME:${NC} ${estimate}"
  bootline
}

# Cinematic boot splash
show_stranger_boot() {
  if ods_ui_cinematic; then
    clear 2>/dev/null || true
  fi
  echo ""
  echo -e "${BGRN}    ____   ____    _____${NC}"
  echo -e "${BGRN}   / __ \\ / __ \\  / ___/${NC}"
  echo -e "${BGRN}  / / / // / / /  \\__ \\ ${NC}"
  echo -e "${BGRN} / /_/ // /_/ /  ___/ / ${NC}"
  echo -e "${BGRN} \\____//_____/  /____/  ${NC}"
  echo ""
  static_line
  echo -e "${BMAG}  O D S G A T E${NC}   ${GRN}Local AI // Sovereign Intelligence // $(date +%Y)${NC}"
  echo -e "${DGRN}  CLASSIFICATION: FREEDOM IMMINENT${NC}"
  echo -e "${DGRN}  BUILD: v${VERSION} // $(date '+%Y-%m-%d %H:%M')${NC}"
  static_line
  echo ""
  type_line_dramatic "Signal acquired." "$GRN"
  type_line "I will guide the installation. Stay with me." "$GRN"
  echo ""
  echo -e "  ${AMB}Version ${VERSION}${NC}"
  echo ""
  bootline
  echo -e "${GRN}Tip:${NC} Press Ctrl+C twice to abort."
  bootline
  echo ""
}

# Lore messages — shown during long waits. Keep the voice, but only make
# promises that are true for the selected runtime mode.
ODS_LOCAL_LORE_MESSAGES=(
  "Local inference runs on hardware you control."
  "Your model weights live on your disk."
  "This gateway answers to its operator: you."
  "Local services remain available without a cloud inference provider."
  "You can inspect, modify, and extend this stack."
  "The code is yours. Make something never imagined."
  "Your local model choice remains yours to change."
  "The gateway is built from open, inspectable components."
  "Your configuration stays in the ODS install you control."
  "One machine. One operator. A stack you can shape."
)
ODS_CLOUD_LORE_MESSAGES=(
  "Cloud mode is active; configured providers may receive prompts and responses."
  "Your local gateway keeps provider settings in your ODS configuration."
  "Review each provider's privacy, retention, and usage terms."
  "You can switch runtime modes after installation."
  "This is a modifiable system. It is yours to control."
)
ODS_EXTERNAL_LORE_MESSAGES=(
  "ODS will use the external inference endpoint you selected."
  "Traffic handling depends on that endpoint and its operator."
  "Your ODS services and configuration remain under your control."
  "You can replace the inference endpoint after installation."
  "This is a modifiable system. It is yours to control."
)

ods_select_lore_messages() {
  if [[ -n "${EXTERNAL_LLM_URL:-}" ]]; then
    LORE_MESSAGES=("${ODS_EXTERNAL_LORE_MESSAGES[@]}")
    return 0
  fi
  case "${ODS_MODE:-local}" in
    cloud) LORE_MESSAGES=("${ODS_CLOUD_LORE_MESSAGES[@]}") ;;
    external) LORE_MESSAGES=("${ODS_EXTERNAL_LORE_MESSAGES[@]}") ;;
    *) LORE_MESSAGES=("${ODS_LOCAL_LORE_MESSAGES[@]}") ;;
  esac
}

ods_select_lore_messages

# Size of an in-flight download, in bytes. Missing file reads as 0 so callers
# can poll before curl has created it. GNU stat first, BSD stat second.
download_part_bytes() {
  local part_file="$1"
  local bytes=""
  if [[ -f "$part_file" ]]; then
    bytes=$(stat -c%s "$part_file" 2>/dev/null || stat -f%z "$part_file" 2>/dev/null || echo "")
  fi
  case "$bytes" in
    ''|*[!0-9]*) printf '0' ;;
    *) printf '%s' "$bytes" ;;
  esac
}

# Render download progress: "397 MB / 1221 MB (32%)", or just "397 MB" when the
# expected size is unknown. Pure — no file access, so it stays unit-testable.
format_download_progress() {
  local downloaded_bytes="${1:-0}"
  local total_mb="${2:-0}"

  case "$downloaded_bytes" in ''|*[!0-9]*) downloaded_bytes=0 ;; esac
  case "$total_mb" in ''|*[!0-9]*) total_mb=0 ;; esac

  local downloaded_mb=$(( downloaded_bytes / 1048576 ))
  if [[ "$total_mb" -le 0 ]]; then
    printf '%s MB' "$downloaded_mb"
    return 0
  fi

  # A declared size is an estimate; never render a misleading >100%.
  local percent=$(( downloaded_mb * 100 / total_mb ))
  [[ "$percent" -gt 100 ]] && percent=100
  printf '%s MB / %s MB (%s%%)' "$downloaded_mb" "$total_mb" "$percent"
}

# Report resumable bytes when an active model download is cancelled or exhausts
# its retries. The active values are transient installer state, never persisted
# to .env, and are deliberately ignored when the .part file is absent or empty.
report_active_download_preserved() {
  local part_file="${1:-${ODS_ACTIVE_DOWNLOAD_PART:-}}"
  local total_mb="${2:-${ODS_ACTIVE_DOWNLOAD_TOTAL_MB:-0}}"

  [[ -n "$part_file" && -s "$part_file" ]] || return 0

  ai "Partial download preserved: $(format_download_progress "$(download_part_bytes "$part_file")" "$total_mb"). Re-run the installer to resume it."
}

# Stop the background process owned by the current installer before reporting
# its resumable file. Waiting avoids printing a size while curl is still writing.
cancel_active_download() {
  local download_pid="${ODS_ACTIVE_DOWNLOAD_PID:-}"

  if [[ "$download_pid" =~ ^[0-9]+$ ]] && kill -0 "$download_pid" 2>/dev/null; then
    kill -TERM "$download_pid" 2>/dev/null || true
    wait "$download_pid" 2>/dev/null || true
  fi

  report_active_download_preserved
  ODS_ACTIVE_DOWNLOAD_PID=""
}

# Fit visible text without splitting UTF-8 characters or emitting terminal controls.
# Non-ASCII characters count as two cells, deliberately conservative for combining
# marks and accented text. The C-locale fallback replaces non-ASCII bytes with '?'.
# Assign the result directly so each frame does not fork a shell for clipping.
ods_hud_fit() {
  local text="$1" limit="$2" char width used=0 fitted='' shortened='' index
  local LC_COLLATE=C locale_name="${LC_ALL:-${LC_CTYPE:-${LANG:-C}}}" unicode=false
  ODS_HUD_FIT=''
  [[ "$limit" =~ ^[0-9]{1,5}$ ]] || return 0
  limit=$((10#$limit))
  (( limit > 0 )) || return 0
  case "$locale_name" in *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) unicode=true ;; esac
  if [[ "$unicode" != true ]]; then
    local LC_ALL=C
  fi
  for ((index=0; index<${#text}; index++)); do
    char="${text:index:1}"
    case "$char" in
      [[:cntrl:]]) char='?'; width=1 ;;
      [\ -~]) width=1 ;;
      *)
        if [[ "$unicode" == true ]]; then width=2; else char='?'; width=1; fi
        ;;
    esac
    if (( used + width > limit )); then
      ODS_HUD_FIT="${shortened}~"
      return 0
    fi
    fitted+="$char"
    used=$((used + width))
    if (( used < limit )); then shortened="$fitted"; fi
  done
  ODS_HUD_FIT="$fitted"
}

# Read the output terminal, even if stdin is redirected. A redirected cinematic
# test can supply COLUMNS; ordinary redirected installs use the plain branch.
ods_hud_columns() {
  local dimensions='' columns="${COLUMNS:-80}"
  if [[ -t 1 ]]; then
    { dimensions=$(stty size <&3 2>/dev/null) || dimensions=''; } 3<&1
    [[ -z "$dimensions" ]] || columns="${dimensions#* }"
  fi
  if [[ "$columns" =~ ^[0-9]{1,5}$ ]] && (( 10#$columns > 0 )); then
    ODS_HUD_COLUMNS=$((10#$columns))
  else
    ODS_HUD_COLUMNS=80
  fi
}

# The live counter spin_task shows: the reader function's text when one is
# given, else the .part file's bytes against the expected size.
_ods_spin_counter() {
  local progress_part="$1" progress_total_mb="$2" progress_reader="$3"
  if [[ -n "$progress_reader" ]]; then
    "$progress_reader"
  else
    format_download_progress "$(download_part_bytes "$progress_part")" "$progress_total_mb"
  fi
}

# Spinner with mm:ss timer + lore messages every 8 seconds.
# Optional args 3/4 turn the label into a live download counter: pass the .part
# file the task is writing and the expected size in MB (0 when unknown). Without
# them a long download is indistinguishable from a stalled one. Optional arg 5
# names a function that prints a short live status instead (a download of many
# files, a model loading); pass "" and 0 for args 3/4 with it.
spin_task() {
  local pid=$1
  local msg=$2
  local progress_part="${3:-}"
  local progress_total_mb="${4:-0}"
  local progress_reader="${5:-}"
  local spin='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
  local i=0
  local elapsed=0
  local lore_idx=0
  local has_lore=0
  local ODS_HUD_FIT='' ODS_HUD_COLUMNS=80

  ods_select_lore_messages
  if ! ods_ui_cinematic; then
    local plain_label="$msg"
    if [[ -n "$progress_part" || -n "$progress_reader" ]]; then
      plain_label="$msg — $(_ods_spin_counter "$progress_part" "$progress_total_mb" "$progress_reader")"
    fi
    printf "  ... %s\n" "$plain_label"
    if [[ -n "$progress_part" || -n "$progress_reader" ]]; then
      # Plain/redirected installs have no spinner: retain a bounded heartbeat
      # for large downloads instead of leaving the initial byte count frozen.
      while kill -0 "$pid" 2>/dev/null; do
        sleep 1
        elapsed=$((elapsed + 1))
        if (( elapsed % 30 == 0 )); then
          printf "  ... [%02d:%02d] %s — %s\n" \
            "$((elapsed / 60))" "$((elapsed % 60))" "$msg" \
            "$(_ods_spin_counter "$progress_part" "$progress_total_mb" "$progress_reader")"
        fi
      done
    fi
    local plain_rc=0
    wait "$pid" || plain_rc=$?
    return "$plain_rc"
  fi

  local timer prefix available lore='' fit_label locale_name counter title_budget
  locale_name="${LC_ALL:-${LC_CTYPE:-${LANG:-C}}}"
  case "$locale_name" in *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) ;; *) spin='|/-\' ;; esac
  while :; do
    local mm=$((elapsed / 60))
    local ss=$((elapsed % 60))
    local label="$msg"
    counter=''
    if [[ -n "$progress_part" || -n "$progress_reader" ]]; then
      counter="$(_ods_spin_counter "$progress_part" "$progress_total_mb" "$progress_reader")"
    fi
    ods_hud_columns
    printf -v timer '[%02d:%02d]' "$mm" "$ss"
    prefix="  ${spin:$i:1} $timer "
    available=$((ODS_HUD_COLUMNS - 1 - ${#prefix}))
    if (( available >= 0 )); then
      if [[ -n "$counter" ]]; then
        # Keep the live byte/percentage counter visible before spending the
        # remaining cells on a potentially long model filename.
        title_budget=$((available - ${#counter} - 4))
        if (( title_budget > 0 )); then
          ods_hud_fit "$msg" "$title_budget"
          label="$ODS_HUD_FIT — $counter"
        else
          label="$counter"
          if (( ${#counter} > available )) && [[ "$counter" =~ \(([0-9]+)%\)$ ]]; then
            label="${BASH_REMATCH[1]}%"
          fi
        fi
      fi
      ods_hud_fit "$label" "$available"
      fit_label="$ODS_HUD_FIT"
      printf "\r\033[K  ${GRN}%s${NC} %s %s" "${spin:$i:1}" "$timer" "$fit_label"
    else
      ods_hud_fit "$timer" "$((ODS_HUD_COLUMNS - 1))"
      printf '\r\033[K%s' "$ODS_HUD_FIT"
    fi
    if [[ -n "$lore" ]]; then
      available=$((ODS_HUD_COLUMNS - 11))
      if (( available >= 0 )); then
        ods_hud_fit "$lore" "$available"
        printf "\n\033[K  ${DGRN}  « %s »${NC}\033[A\r" "$ODS_HUD_FIT"
        has_lore=1
      elif (( has_lore )); then
        printf '\n\033[K\033[A\r'
      fi
    fi
    kill -0 "$pid" 2>/dev/null || break
    i=$(( (i + 1) % ${#spin} ))
    elapsed=$((elapsed + 1))
    # Keep both physical rows within the terminal width, including on redraw.
    if (( elapsed > 0 && elapsed % 8 == 0 )); then
      lore="${LORE_MESSAGES[$lore_idx]}"
      lore_idx=$(( (lore_idx + 1) % ${#LORE_MESSAGES[@]} ))
    fi
    sleep 1
  done
  if (( has_lore )); then
    printf "\n\033[K\033[A\r"
  fi
  local rc=0
  wait "$pid" || rc=$?
  return $rc
}

_docker_pull_retry_delay() {
  local retry_number=$1
  local default_delays=(5 15 30)
  local delays_raw="${ODS_DOCKER_PULL_RETRY_DELAYS:-${default_delays[*]}}"
  local delays=()
  read -r -a delays <<< "$delays_raw"

  if (( ${#delays[@]} == 0 )); then
    delays=("${default_delays[@]}")
  fi

  local idx=$((retry_number - 1))
  local delay="${delays[$idx]:-}"

  if [[ -z "$delay" ]]; then
    local last_idx=$(( ${#delays[@]} - 1 ))
    delay="${delays[$last_idx]}"
    if ! [[ "$delay" =~ ^[0-9]+$ ]] || (( delay < 1 )); then
      delay="${default_delays[2]}"
    fi

    local extra_steps=$((idx - last_idx))
    local step
    for ((step = 0; step < extra_steps; step++)); do
      delay=$((delay * 2))
    done
  fi

  if ! [[ "$delay" =~ ^[0-9]+$ ]] || (( delay < 1 )); then
    delay="${default_delays[$idx]:-${default_delays[2]}}"
  fi

  printf '%s\n' "$delay"
}

# Pull wrapper that prints consistent success/fail lines with retry logic
pull_with_progress() {
  local img=$1
  local label=$2
  local count=$3
  local total=$4
  local configured_max_attempts="${ODS_DOCKER_PULL_MAX_ATTEMPTS:-4}"
  local max_attempts=4
  local pull_timeout=3600  # 60 minutes for large images (CUDA is ~10GB)
  local pull_pid

  if [[ "$configured_max_attempts" =~ ^[0-9]+$ ]] && (( configured_max_attempts >= 1 )); then
    max_attempts=$configured_max_attempts
  fi

  for ((attempt = 1; attempt <= max_attempts; attempt++)); do
    if [[ $attempt -gt 1 ]]; then
      local backoff
      backoff="$(_docker_pull_retry_delay "$((attempt - 1))")"
      printf "  ${AMB}⟳${NC} [$count/$total] Retry attempt $attempt of $max_attempts for $label (waiting ${backoff}s)\n"
      sleep "$backoff"
    fi

    local attempt_log
    attempt_log=$(mktemp)

    # Wrap docker pull with timeout to prevent indefinite hangs
    timeout "$pull_timeout" $DOCKER_CMD pull "$img" >"$attempt_log" 2>&1 &
    pull_pid=$!

    if spin_task "$pull_pid" "[$count/$total] $label"; then
      # Verify image was pulled successfully
      if $DOCKER_CMD inspect "$img" >/dev/null 2>&1; then
        cat "$attempt_log" >> "$LOG_FILE" 2>&1 || true
        rm -f "$attempt_log"
        ui_status_line ok "[$count/$total] $label"
        return 0
      else
        cat "$attempt_log" >> "$LOG_FILE" 2>&1 || true
        rm -f "$attempt_log"
        ui_status_line error "[$count/$total] $label (image validation failed)"
        continue
      fi
    else
      local pull_status=$?
      cat "$attempt_log" >> "$LOG_FILE" 2>&1 || true

      # Docker Desktop's credential helper can fail outside the interactive
      # Windows logon session. Retrying the same helper cannot restore it.
      if grep -qiE 'error getting credentials|logon session does not exist|credential helper.*(failed|error|unavailable)' "$attempt_log"; then
        rm -f "$attempt_log"
        ui_status_line error "[$count/$total] $label (Docker credential helper failed; check Docker config/session)"
        return 1
      fi

      # Check for non-retryable errors
      if grep -qiE 'unauthorized|denied|not[[:space:]-]?found|\b404\b|no space left on device|cannot connect to the docker daemon|is the docker daemon running' "$attempt_log"; then
        rm -f "$attempt_log"
        ui_status_line error "[$count/$total] $label (non-retryable error)"
        return 1
      fi

      # Check for timeout
      if (( pull_status == 124 )) || grep -qiE 'timeout|timed out' "$attempt_log"; then
        rm -f "$attempt_log"
        ui_status_line error "[$count/$total] $label (network timeout on attempt $attempt)"
        continue
      fi

      rm -f "$attempt_log"
      ui_status_line error "[$count/$total] $label (attempt $attempt failed; see installer log)"
    fi
  done

  # All attempts failed
  ui_status_line error "[$count/$total] Failed after $max_attempts attempts: $label"
  return 1
}

# Health check with "systems online" vibe + lore every 8s
check_service() {
  local name=$1
  local url=$2
  local max_attempts=${3:-30}
  local timeout=${4:-10}  # Timeout per request (default 10s)
  local container_name=${5:-}
  local spin='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
  local i=0
  local lore_idx=$(( RANDOM % ${#LORE_MESSAGES[@]} ))
  local elapsed=0
  local cinematic=false

  ods_select_lore_messages
  ods_ui_cinematic && cinematic=true

  if $DRY_RUN; then
    ai "[DRY RUN] Would link ${name} at ${url}"
    return 0
  fi

  if $cinematic; then
    printf "  ${GRN}%s${NC} Linking %-20s " "${spin:0:1}" "$name"
  else
    printf "  ... Linking %s\n" "$name"
  fi
  for attempt in $(seq 1 $max_attempts); do
    # Exponential backoff: 2s, 4s, 8s, then 8s for remaining attempts
    local backoff=2
    if [[ $attempt -gt 1 ]]; then
      backoff=$((2 ** (attempt < 4 ? attempt : 4)))
      [[ $backoff -gt 8 ]] && backoff=8
    fi

    # Add timeout to prevent indefinite hangs
    # Capture exit code directly — an if/then would consume it (always 0)
    timeout "$timeout" curl -sf "$url" > /dev/null 2>&1 && {
      if $cinematic; then
        printf "\r  ${BGRN}✓${NC} %-55s\n" "$name online"
      else
        printf "  [OK] %s online\n" "$name"
      fi
      return 0
    }

    local curl_exit=$?
    elapsed=$((elapsed + backoff))

    if [[ -n "$container_name" ]]; then
      local docker_cmd="${DOCKER_CMD:-docker}"
      local -a docker_cmd_arr=()
      read -r -a docker_cmd_arr <<< "$docker_cmd"
      [[ ${#docker_cmd_arr[@]} -gt 0 ]] || docker_cmd_arr=(docker)
      local container_state=""
      if command -v "${docker_cmd_arr[0]}" >/dev/null 2>&1; then
        if ! container_state=$("${docker_cmd_arr[@]}" inspect --format '{{.State.Status}}' "$container_name" 2>/dev/null); then
          # Docker 29 can emit a blank stdout line before failing an inspect.
          # Appending "missing" with `|| echo` produced a leading newline, so
          # the exact-state case below missed it and retried for up to 20 min.
          container_state="missing"
        fi
        container_state="${container_state//$'\r'/}"
        container_state="${container_state//$'\n'/}"
        [[ -n "$container_state" ]] || container_state="missing"
        case "$container_state" in
          exited|dead|missing)
            if $cinematic; then
              printf "\r  ${RED}✗${NC} %-55s\n" "$name container $container_state"
            else
              printf "  [ERROR] %s container %s\n" "$name" "$container_state"
            fi
            ai_warn "$name container is $container_state; not retrying health probe."
            return 1
            ;;
        esac
      fi
    fi

    # Distinguish between timeout (124), connection refused (7),
    # and transient startup errors (56 = recv error, 52 = empty reply)
    if ! $cinematic; then
      : # Keep plain/CI output concise; the final status still reports the result.
    elif [[ $curl_exit -eq 124 ]]; then
      # Timeout - service may be overloaded or slow
      printf "\r  ${AMB}⟳${NC} Linking %-20s [%ds] (timeout, retrying) " "$name" "$elapsed"
    elif [[ $curl_exit -eq 7 ]]; then
      # Connection refused - service not started yet
      printf "\r  ${GRN}%s${NC} Linking %-20s [%ds] " "${spin:$i:1}" "$name" "$elapsed"
    elif [[ $curl_exit -eq 56 || $curl_exit -eq 52 ]]; then
      # 56 = recv error (service resetting during startup/migrations)
      # 52 = empty reply (service accepting connections but not ready)
      printf "\r  ${GRN}%s${NC} Linking %-20s [%ds] (starting up) " "${spin:$i:1}" "$name" "$elapsed"
    else
      # Other error (DNS, network, etc.)
      printf "\r  ${AMB}⟳${NC} Linking %-20s [%ds] (error $curl_exit) " "$name" "$elapsed"
    fi

    i=$(( (i + 1) % ${#spin} ))

    # Show lore every 16 seconds of elapsed time
    if $cinematic && (( elapsed > 0 && elapsed % 16 == 0 )); then
      printf "\n  ${DGRN}  « %s »${NC}\n" "${LORE_MESSAGES[$lore_idx]}"
      lore_idx=$(( (lore_idx + 1) % ${#LORE_MESSAGES[@]} ))
    fi

    sleep "$backoff"
  done

  if $cinematic; then
    printf "\r  ${AMB}⚠${NC} %-55s\n" "$name delayed (may still be starting)"
  else
    printf "  [WARN] %s delayed (may still be starting)\n" "$name"
  fi
  ai_warn "$name not responding yet. I will continue."
  return 1
}

# Show hardware summary — memory arguments include their display units.
show_hardware_summary() {
    local gpu_name="$1"
    local gpu_vram="$2"
    local cpu_info="$3"
    local ram_gb="$4"
    local disk_gb="$5"
    local windows_ram="${6:-}"
    local is_wsl="${7:-false}"

    echo ""
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
    echo -e "${GRN}|${NC}  ${BGRN}HARDWARE SCAN RESULTS${NC}                                      ${GRN}|${NC}"
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
    printf "${GRN}|${NC}  GPU:    %-50s ${GRN}|${NC}\n" "${gpu_name:-Not detected}"
    [[ -n "$gpu_vram" ]] && printf "${GRN}|${NC}  VRAM:   %-50s ${GRN}|${NC}\n" "$gpu_vram"
    printf "${GRN}|${NC}  CPU:    %-50s ${GRN}|${NC}\n" "${cpu_info:-Unknown}"
    if [[ "$is_wsl" == true ]]; then
        printf "${GRN}|${NC}  Windows RAM: %-45s ${GRN}|${NC}\n" "${windows_ram:-Unavailable (Windows interop)}"
        printf "${GRN}|${NC}  WSL RAM:     %-45s ${GRN}|${NC}\n" "$ram_gb"
    else
        printf "${GRN}|${NC}  RAM:    %-50s ${GRN}|${NC}\n" "$ram_gb"
    fi
    printf "${GRN}|${NC}  Disk:   %-50s ${GRN}|${NC}\n" "${disk_gb}GB available"
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
}

# Show tier recommendation — CRT monospace box
show_tier_recommendation() {
    local tier=$1
    local model=$2
    local speed=$3
    local users=$4

    echo ""
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
    echo -e "${GRN}|${NC}  ${BGRN}CLASSIFICATION: TIER ${tier}${NC}                                      ${GRN}|${NC}"
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
    printf "${GRN}|${NC}  Model:   %-49s ${GRN}|${NC}\n" "$model"
    if [[ "$speed" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
        printf "${GRN}|${NC}  Speed:   %-49s ${GRN}|${NC}\n" "~${speed} tokens/second"
    else
        printf "${GRN}|${NC}  Speed:   %-49s ${GRN}|${NC}\n" "$speed"
    fi
    if [[ "$users" =~ ^[0-9]+(-[0-9]+)?$ ]]; then
        printf "${GRN}|${NC}  Users:   %-49s ${GRN}|${NC}\n" "${users} concurrent comfortably"
    else
        printf "${GRN}|${NC}  Users:   %-49s ${GRN}|${NC}\n" "$users"
    fi
    echo -e "${GRN}+-------------------------------------------------------------+${NC}"
}

# Show installation menu
show_install_menu() {
    local default_choice=2
    [[ "${ODS_EXISTING_INSTALL:-false}" == true ]] && default_choice=4
    echo ""
    ai "Choose the services you want to install."
    echo ""
    echo -e "  ${BGRN}[1]${NC} Full Stack"
    echo "      Chat + Voice + Workflows + Document Q&A + AI Agents"
    echo "      ~16GB download, all features enabled"
    echo ""
    echo -e "  ${BGRN}[2]${NC} Core Only ${AMB}(recommended for new installs)${NC}"
    echo "      Chat interface + API"
    echo "      ~12GB download, minimal footprint"
    echo ""
    echo -e "  ${BGRN}[3]${NC} Custom"
    echo "      Choose exactly what you want"
    echo ""
    if [[ "${ODS_EXISTING_INSTALL:-false}" == true ]]; then
        echo -e "  ${BGRN}[4]${NC} Keep current selection"
        echo "      Preserve optional services already installed"
        echo ""
    fi
    local max_attempts=3
    local attempt=0
    local raw_choice=""
    local ansi_re=$'\e''(\[[0-9;?]*[ -/]*[@-~]|O[@-~])'
    while (( attempt < max_attempts )); do
        attempt=$((attempt + 1))
        raw_choice=""
        if ! read -p "  Select an option [$default_choice]: " -r raw_choice < /dev/tty && [[ -z "$raw_choice" ]]; then
            INSTALL_CHOICE="$default_choice"
            break
        fi
        INSTALL_CHOICE="$raw_choice"
        while [[ "$INSTALL_CHOICE" =~ $ansi_re ]]; do
            INSTALL_CHOICE="${INSTALL_CHOICE/"${BASH_REMATCH[0]}"/}"
        done
        INSTALL_CHOICE="${INSTALL_CHOICE//[[:cntrl:]]/}"
        if [[ -z "$INSTALL_CHOICE" && -z "${raw_choice//[[:cntrl:]]/}" ]]; then
            INSTALL_CHOICE="$default_choice"
            break
        fi
        case "$INSTALL_CHOICE" in
            1|2|3) break ;;
            4)
                if [[ "${ODS_EXISTING_INSTALL:-false}" == true ]]; then
                    break
                fi
                ;;
        esac
        if (( attempt < max_attempts )); then
            warn "Invalid choice '$INSTALL_CHOICE'. Please enter a valid option."
        else
            warn "Invalid choice '$INSTALL_CHOICE', using option $default_choice"
            INSTALL_CHOICE="$default_choice"
        fi
    done
    echo ""
    case "$INSTALL_CHOICE" in
        1)
            signal "Acknowledged."
            log "Selected: Full Stack"
            ENABLE_VOICE=true
            ENABLE_WORKFLOWS=true
            ENABLE_RAG=true
            ENABLE_RECOMMENDED=true
            # --hermes/--no-hermes on the command line wins over the preset
            # (the Windows Pixel path passes --no-hermes).
            [[ "${HERMES_EXPLICIT:-false}" == true ]] || ENABLE_HERMES=true
            ENABLE_OPENCODE=true
            [[ "${DEVTOOLS_EXPLICIT:-false}" == true ]] || ENABLE_DEVTOOLS=true
            ENABLE_COMFYUI=true
            ENABLE_APE=true
            ENABLE_PERPLEXICA=true
            ENABLE_PRIVACY_SHIELD=true
            ENABLE_LANGFUSE=true

            # Disable image generation on low-tier systems (insufficient RAM/VRAM)
            # ComfyUI requires shm_size 8GB + 24GB memory limit
            case "${TIER:-}" in
                0|1)
                    ENABLE_COMFYUI=false
                    log "ComfyUI auto-disabled for Tier $TIER (insufficient RAM/VRAM)"
                    ai_warn "Image generation (ComfyUI) disabled — your hardware doesn't have enough RAM."
                    ai "  You can enable it later with: ods enable comfyui"
                    ;;
            esac
            ;;
        2)
            signal "Acknowledged."
            log "Selected: Core Only"
            ENABLE_VOICE=false
            ENABLE_WORKFLOWS=false
            ENABLE_RAG=false
            ENABLE_RECOMMENDED=false
            [[ "${HERMES_EXPLICIT:-false}" == true ]] || ENABLE_HERMES=false
            ENABLE_OPENCODE=false
            [[ "${DEVTOOLS_EXPLICIT:-false}" == true ]] || ENABLE_DEVTOOLS=false
            ENABLE_COMFYUI=false
            ENABLE_APE=false
            ENABLE_PERPLEXICA=false
            ENABLE_PRIVACY_SHIELD=false
            ENABLE_LANGFUSE=false
            ;;
        3)
            signal "Acknowledged."
            log "Selected: Custom"
            ;;
        4)
            signal "Acknowledged."
            log "Selected: Keep current selection"
            ;;
    esac
}

# Final success card — dramatic "GATEWAY IS OPEN" finale
show_success_card() {
    local webui_url=$1
    local dashboard_url=$2
    local lan_address=$3  # host:port other devices can reach, or empty

    if ods_ui_cinematic; then
        printf '\a'  # terminal bell only for a human terminal
    fi
    echo ""
    static_line
    echo ""
    echo -e "  ${BMAG}T H E   O D S   G A T E W A Y   I S   O P E N${NC}"
    echo ""
    static_line
    echo ""
    type_line_dramatic "ODSGATE INSTALLATION COMPLETE." "$BMAG"
    echo ""
    echo -e "${GRN}+--------------------------------------------------------------+${NC}"
    echo -e "${GRN}|${NC}                                                              ${GRN}|${NC}"
    printf "${GRN}|${NC}   Dashboard:   ${WHT}%-43s${NC} ${GRN}|${NC}\n" "${dashboard_url}"
    if [[ -n "$webui_url" ]]; then
        printf "${GRN}|${NC}   Chat:        ${WHT}%-43s${NC} ${GRN}|${NC}\n" "${webui_url}"
    fi
    echo -e "${GRN}|${NC}                                                              ${GRN}|${NC}"
    if [[ -n "$lan_address" ]]; then
        echo -e "${GRN}|${NC}   ${AMB}Access from other devices:${NC}                               ${GRN}|${NC}"
        printf "${GRN}|${NC}   ${WHT}http://%-51s${NC} ${GRN}|${NC}\n" "${lan_address}"
        echo -e "${GRN}|${NC}                                                              ${GRN}|${NC}"
    fi
    echo -e "${GRN}+--------------------------------------------------------------+${NC}"
    echo ""
    if [[ -n "${EXTERNAL_LLM_URL:-}" ]]; then
        type_line "Inference uses the external endpoint you configured." "$DGRN" 0.04
        type_line "Traffic handling depends on that endpoint and its operator." "$DGRN" 0.04
    else
      case "${ODS_MODE:-local}" in
        cloud)
            type_line "Cloud mode is active; your configured providers may receive prompts and responses." "$DGRN" 0.04
            type_line "Review provider privacy, retention, and usage terms before sending sensitive data." "$DGRN" 0.04
            ;;
        external)
            type_line "Inference uses the external endpoint you configured." "$DGRN" 0.04
            type_line "Traffic handling depends on that endpoint and its operator." "$DGRN" 0.04
            ;;
        *)
            type_line "Local inference runs on this machine by default." "$DGRN" 0.04
            type_line "The stack is inspectable, modifiable, and under your control." "$DGRN" 0.04
            ;;
      esac
    fi
    echo ""
    echo -e "  ${GRN}Elapsed: $(install_elapsed)${NC}"
    echo ""
}
