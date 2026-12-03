#!/usr/bin/env bash
# Library extensions must point at llama-server's real port (8080) and tell
# owners to use an OpenAI-compatible component, which llama-server serves.
# shellcheck disable=SC2016  # the patterns below are literal compose/Markdown text
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIBRARY="$ROOT_DIR/extensions/library"
LANGFLOW="$LIBRARY/workflows/langflow/README.md"
FLOWISE="$LIBRARY/workflows/flowise/README.md"
CREWAI="$LIBRARY/services/crewai/compose.yaml"

fail() {
    echo "[FAIL] $*" >&2
    exit 1
}

if grep -rn 'llama-server:8000' "$LIBRARY"; then
    fail "library files point at llama-server:8000; llama-server listens on 8080"
fi

grep -qF 'OPENAI_API_BASE=${LLM_API_URL:-http://llama-server:8080}/v1' "$CREWAI" \
    || fail "CrewAI does not default to http://llama-server:8080"

for readme in "$LANGFLOW" "$FLOWISE"; do
    grep -qF '`LLM_API_URL`' "$readme" || fail "$readme does not point owners at LLM_API_URL"
    grep -qF 'http://llama-server:8080/v1' "$readme" || fail "$readme does not name http://llama-server:8080/v1"
    if grep -n '"Ollama"' "$readme"; then
        fail "$readme suggests an Ollama component; llama-server does not serve the Ollama API"
    fi
done

echo "[PASS] Library extensions use the ODS LLM endpoint on port 8080"
