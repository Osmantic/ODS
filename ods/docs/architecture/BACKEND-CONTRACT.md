# Backend Runtime Contract

[Architecture index](README.md) · [Documentation index](../README.md)

Backend contract files supply baseline runtime endpoints. Final placement also
depends on the selected engine and provider: native/external routes and managed
vLLM override the container llama-server defaults. See
[Engine Provider Modes](ENGINE-PROVIDER-MODES.md) and [vLLM setup](../setup/VLLM-SETUP.md).

## Contract Files

- `config/backends/amd.json`
- `config/backends/nvidia.json`
- `config/backends/cpu.json`
- `config/backends/apple.json`

Each contract defines:

- LLM engine/service name
- public API port and health URL
- provider name + internal OpenAI-compatible provider URL (kept for
  compatibility; no installer phase reads them)

## Loader

- `scripts/load-backend-contract.sh`

Example:

```bash
source lib/safe-env.sh
BACKEND_ENV="$(scripts/load-backend-contract.sh --backend amd --env)"
load_env_from_output <<< "$BACKEND_ENV"
echo "$BACKEND_PUBLIC_HEALTH_URL $BACKEND_PROVIDER_URL"
```

## Installer Integration

The modular installer loads backend contracts in `installers/lib/detection.sh` via `load_backend_contract()`. Contract values drive:

- runtime health-check endpoint selection (`installers/phases/12-health.sh`)
- LLM API summary endpoint (`installers/phases/13-summary.sh`)

See [INSTALLER-ARCHITECTURE.md](INSTALLER-ARCHITECTURE.md) for the full module map.
