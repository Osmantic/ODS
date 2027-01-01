#!/usr/bin/env bash
# The install menu must not override an explicit Hermes flag.
# The Windows Pixel path passes --no-hermes; picking "Full Stack" used to turn
# Hermes back on and download it next to Pixel.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
menu_source="$(sed -n '/^show_install_menu() {/,/^}/p' "$ROOT/installers/lib/ui.sh")"
[[ -n "$menu_source" ]] || { echo "FAIL: show_install_menu not found" >&2; exit 1; }
# Answer the prompt from stdin instead of the terminal.
menu_source="${menu_source//< \/dev\/tty/}"

pass=0
fail=0
# The colors and flags below are read by the eval'd show_install_menu.
# shellcheck disable=SC2034
expect() {
    local label="$1" choice="$2" explicit="$3" initial="$4" want="$5" agent="${6:-HERMES}" existing="${7:-false}" got
    got="$(
        ai() { :; }; ai_warn() { :; }; warn() { :; }; log() { :; }; signal() { :; }
        BGRN='' AMB='' NC=''
        eval "$menu_source"
        printf -v "${agent}_EXPLICIT" '%s' "$explicit"
        printf -v "ENABLE_${agent}" '%s' "$initial"
        ODS_EXISTING_INSTALL="$existing"
        TIER=3
        show_install_menu >/dev/null <<<"$choice"
        selected_var="ENABLE_${agent}"
        printf '%s' "${!selected_var}"
    )"
    if [[ "$got" == "$want" ]]; then
        echo "PASS: $label"
        pass=$((pass + 1))
    else
        echo "FAIL: $label (ENABLE_${agent}=$got, expected $want)"
        fail=$((fail + 1))
    fi
}

expect 'Full Stack keeps explicit --no-hermes' 1 true false false
expect 'Enter (default Full Stack) keeps explicit --no-hermes' '' true false false
expect 'Invalid choice keeps explicit --no-hermes' x true false false
expect 'Core Only keeps explicit --hermes' 2 true true true
expect 'Full Stack still enables Hermes without a flag' 1 false false true
expect 'Core Only still disables Hermes without a flag' 2 false true false
expect 'Fresh Enter selects Core Only' '' false true false
expect 'Fresh invalid choice selects Core Only' x false true false
expect 'Existing Enter keeps disabled Hermes' '' false false false HERMES true
expect 'Existing invalid choice keeps disabled Hermes' x false false false HERMES true
expect 'Existing Enter keeps enabled Hermes' '' false true true HERMES true
expect 'Existing Keep current keeps disabled Hermes' 4 false false false HERMES true
expect 'Fresh Keep current resolves to Core Only' 4 false true false HERMES false
expect 'CSI Up-arrow prefixed Full Stack' $'\e[A1' false false true
expect 'SS3 arrow prefixed Full Stack' $'\eOA1' false false true
expect 'Multiple CSI sequences prefixed Full Stack' $'\e[A\e[B1' false false true
expect 'Trailing CSI sequence on Full Stack' $'1\e[D' false false true
expect 'Bracketed paste and SGR around Full Stack' $'\e[?2004h\e[1;31m1\e[?2004l' false false true
expect 'Invalid choice re-prompts and accepts retry' $'x\n1' false false true
expect 'Escape-only input re-prompts instead of defaulting' $'\e[A\n1' false false true
expect 'Fresh option 4 re-prompts and accepts retry' $'4\n1' false false true
expect 'CRLF Enter selects default Core Only' $'\r' false true false
expect 'Three invalid choices fall back to default' $'x\ny\nz' false true false

# Verify warning counts, sanitized warnings, and no-newline EOF handling.
expect_menu_trace() {
    local label="$1" input="$2" want_choice="$3" want_warns="$4" got
    got="$(
        ai() { :; }; ai_warn() { :; }; log() { :; }; signal() { :; }
        warn() { printf 'WARN:%s\n' "$1" >&2; }
        BGRN='' AMB='' NC=''
        eval "$menu_source"
        HERMES_EXPLICIT=false ENABLE_HERMES=false ODS_EXISTING_INSTALL=false TIER=3
        show_install_menu 2>&1 >/dev/null < <(printf '%s' "$input")
        printf 'CHOICE:%s' "$INSTALL_CHOICE"
    )"
    if [[ "$got" == "${want_warns}CHOICE:${want_choice}" ]]; then
        echo "PASS: $label"
        pass=$((pass + 1))
    else
        echo "FAIL: $label (got=[$got], expected=[${want_warns}CHOICE:${want_choice}])"
        fail=$((fail + 1))
    fi
}

expect_menu_trace 'No-newline CSI-prefixed choice selects 1 with no warnings' $'\e[A1' 1 ''
expect_menu_trace 'Escape-only warns sanitized empty then accepts 1' $'\e[A\n1\n' 1 $'WARN:Invalid choice \'\'. Please enter a valid option.\n'
expect_menu_trace 'CRLF Enter accepts default 2 with no warnings' $'\r\n' 2 ''
expect_menu_trace 'Three invalid attempts warn twice then fall back' $'x\ny\nz\n' 2 $'WARN:Invalid choice \'x\'. Please enter a valid option.\nWARN:Invalid choice \'y\'. Please enter a valid option.\nWARN:Invalid choice \'z\', using option 2\n'
expect_menu_trace 'Empty EOF selects default 2 with no warnings' '' 2 ''
expect_menu_trace 'Single invalid before EOF falls back to default 2' $'x' 2 $'WARN:Invalid choice \'x\'. Please enter a valid option.\n'

# The legacy OpenClaw extension was removed; no preset may select it.
if grep -q 'OPENCLAW' <<<"$menu_source"; then
    echo "FAIL: install menu still selects the removed legacy OpenClaw extension"
    fail=$((fail + 1))
else
    echo "PASS: install menu no longer selects the removed legacy OpenClaw extension"
    pass=$((pass + 1))
fi

echo "Results: $pass passed, $fail failed"
[[ "$fail" -eq 0 ]]
