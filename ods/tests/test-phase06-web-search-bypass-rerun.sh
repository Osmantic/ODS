#!/usr/bin/env bash
# A Linux installer rerun regenerates .env from phase 06's template. An owner
# who opted in to BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true must keep it:
# the rerun must not silently fall back to Compose's false default.
# Renders phase 06's shipped reader, producer and template line.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PHASE="$ROOT_DIR/installers/phases/06-directories.sh"
# shellcheck source=../lib/safe-env.sh
. "$ROOT_DIR/lib/safe-env.sh"
# shellcheck source=../lib/dotenv-quote.sh
. "$ROOT_DIR/lib/dotenv-quote.sh"

PASS=0
FAIL=0
pass() { PASS=$((PASS + 1)); printf '[PASS] %s\n' "$1"; }
fail() { FAIL=$((FAIL + 1)); printf '[FAIL] %s\n' "$1" >&2; }

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

# Stands in for installers/lib/logging.sh: print the message and end the run.
# shellcheck disable=SC2329  # called by the extracted producer
error() { printf '[ERROR] %s\n' "$1" >&2; exit 1; }

extract_nested_function() {
    awk -v name="$1" '
        $0 == "    " name "() {" { emit = 1 }
        emit { print }
        emit && $0 == "    }" { exit }
    ' "$PHASE"
}
for reader in _env_get _env_get_explicit_first _phase06_web_search_bypass_value; do
    definition="$(extract_nested_function "$reader")"
    [[ -n "$definition" ]] || { fail "could not extract $reader from phase 06"; exit 1; }
    eval "$definition"
done
# A defined but uncalled producer would leave the template value empty.
grep -qx '    _phase06_web_search_bypass_value' "$PHASE" \
    || { fail "phase 06 no longer calls _phase06_web_search_bypass_value"; exit 1; }

template="$(awk '
    /cat > "\$INSTALL_DIR\/.env" << ENV_EOF/ { body = 1; next }
    body && $0 == "ENV_EOF" { exit }
    body && /^BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=/ { print }
' "$PHASE")"
[[ -n "$template" ]] || { fail "phase 06 no longer writes BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL"; exit 1; }

# Usage: render SAVED_ENV_CONTENT [EXPLICIT_VALUE]
render() {
    printf '%s' "$1" > "$tmp_dir/existing.env"
    (
        unset BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL_VALUE
        [[ $# -lt 2 ]] || export BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL="$2"
        _env_existing="$tmp_dir/existing.env"
        _phase06_web_search_bypass_value
        eval "printf '%s\n' \"$template\""
    )
}

# Usage: expect DESCRIPTION EXPECTED_LINE SAVED_ENV_CONTENT [EXPLICIT_VALUE]
expect() {
    local description="$1" expected="$2" actual
    shift 2
    actual="$(render "$@" 2>&1)" || true  # a failed render is reported below by its output
    if [[ "$actual" == "$expected" ]]; then
        pass "$description"
    else
        fail "$description: got '$actual'"
    fi
}

expect "rerun keeps an owner's bypass=true" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true\n'
expect "rerun decodes a quoted, commented owner value" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL="true" # note\n'
expect "rerun writes an upper-case owner value in lower case" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=TRUE\n'
expect "rerun keeps an explicit false" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false\n'
expect "fresh install defaults the bypass off" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false" ''
expect "an explicit installer environment value wins over the saved one" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=false\n' true
expect "an empty installer environment value keeps the saved one" \
    "BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true" $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=true\n' ''

if invalid_output="$(render $'BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL=yes\n' 2>&1)"; then
    fail "an invalid saved value was accepted: '$invalid_output'"
elif [[ "$invalid_output" == *"BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL must be true or false."* ]]; then
    pass "an invalid saved value ends the install with a clear message"
else
    fail "an invalid saved value failed without the expected message: '$invalid_output'"
fi

printf '\nResult: %d passed, %d failed\n' "$PASS" "$FAIL"
[[ "$FAIL" -eq 0 ]]
