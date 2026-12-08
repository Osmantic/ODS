# ODS Mode Switch

Switch the configured model route between local, cloud and hybrid modes.
Managed vLLM supports local mode only; external routes are installer-managed.
See [Engine Provider Modes](architecture/ENGINE-PROVIDER-MODES.md).

---

## Quick Start

```bash
# Check current mode
ods mode

# Switch to the configured local engine (GPU or sufficient CPU/RAM)
ods mode local

# Switch to cloud mode (LiteLLM + API keys, no GPU needed)
ods mode cloud

# Switch to hybrid mode (local primary, cloud fallback)
ods mode hybrid

# Restart to apply
ods restart
```

---

## How It Works

`ODS_MODE`, `LLM_API_URL` and generated gateway configuration control routing.
Individual apps also have authenticated gateway or model-router endpoints.
Three modes are user-selectable via `ods mode`. AMD GPUs use local mode like
every other GPU. The maintainer contract for provider modes lives in
[Engine Provider Modes](architecture/ENGINE-PROVIDER-MODES.md).

| Mode | `LLM_API_URL` | `ODS_MODE` | LiteLLM config |
|------|---------------|--------------|-----------------|
| **local** | `http://llama-server:8080` | `local` | `config/litellm/local.yaml` |
| **cloud** | `http://litellm:4000` | `cloud` | `config/litellm/cloud.yaml` |
| **hybrid** | `http://litellm:4000` | `hybrid` | `config/litellm/hybrid.yaml` |

The table shows baseline container routes. It is not an instruction to replace
the native, vLLM or external routing saved by your installer.

In local mode, an install whose model runs outside the stack sends requests
through LiteLLM (`LLM_API_URL=http://litellm:4000`): the Windows Portal's
`llama-server.exe` on an AMD GPU, or an external OpenAI-compatible server set
with `--external-llm-url`. Managed vLLM also routes through LiteLLM and
model-router. `ods mode cloud` and `ods mode hybrid` reject managed vLLM without
changing state. External routes reject mode switching until the installer has
removed that route with `--no-external-llm`.

---

## Modes

### Local Mode (default)
Inference uses the configured local engine. Web search and enabled external
integrations still have their own network boundaries.

| Aspect | Details |
|--------|---------|
| **LLM** | llama-server (GGUF), or eligible managed vLLM |
| **Cost** | $0 (electricity only) |
| **Requires** | GPU or CPU with sufficient RAM |
| **Web Search** | Separate configured provider; local model mode does not make search offline |

```bash
ods mode local
```

### Cloud Mode
LLM requests routed through LiteLLM to cloud APIs.

| Aspect | Details |
|--------|---------|
| **LLM** | Claude, GPT-4o, MiniMax via LiteLLM |
| **Cost** | Set by the selected provider and model |
| **Requires** | Internet, API keys |
| **GPU** | Not needed |

```bash
ods mode cloud
```

**Required .env variables:**
```bash
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
```

### Hybrid Mode
Local llama-server as primary, cloud APIs as fallback via LiteLLM.

| Aspect | Details |
|--------|---------|
| **LLM** | Local first, cloud on failure |
| **Cost** | $0 normally, cloud rates on fallback |
| **Requires** | GPU + API keys (recommended) |

```bash
ods mode hybrid
```

### AMD GPUs

AMD GPUs run in local mode on llama.cpp's `llama-server`, like every other GPU:
the Vulkan container image on Linux (ROCm is optional) and `llama-server.exe`
on Windows. The former `lemonade` mode is retired. An installer rerun moves an
install that used it to local mode; until then ODS reads it as `local`. See
[AMD GPUs now run on llama.cpp](operations/MIGRATION-LEMONADE-TO-LLAMACPP.md).

For AMD Strix Halo performance tuning (GRUB, kernel module, sysctl settings), see [`config/system-tuning/README.md`](../config/system-tuning/README.md).

A Lemonade Server you run yourself connects like any other OpenAI-compatible
server; see
[Can ODS reuse a model already running in Ollama or LM Studio?](FAQ.md#can-ods-reuse-a-model-already-running-in-ollama-or-lm-studio).

---

## .env Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ODS_MODE` | `local` | Active mode: `local`, `cloud`, or `hybrid`. The retired `lemonade` value is read as `local` |
| `LLM_API_URL` | `http://llama-server:8080` | Where services send LLM requests |
| `ANTHROPIC_API_KEY` | *(empty)* | Anthropic API key (cloud/hybrid) |
| `OPENAI_API_KEY` | *(empty)* | OpenAI API key (cloud/hybrid) |
| `TOGETHER_API_KEY` | *(empty)* | Together AI API key (optional) |
| `MINIMAX_API_KEY` | *(empty)* | MiniMax API key (optional, cloud/hybrid) |

---

## Installer: `--cloud` Flag

Install in cloud mode (skips GPU detection and model download):

```bash
./install-core.sh --cloud
```

This sets `ODS_MODE=cloud`, `LLM_API_URL=http://litellm:4000`, and auto-enables the LiteLLM extension.

An ordinary installer rerun preserves the valid `ODS_MODE` already stored in
the owner-controlled `.env`. This prevents an upgrade or repair rerun from
silently moving a configured cloud or hybrid installation back to local
inference. An explicit operator selection still wins: use `--cloud` or set
`ODS_MODE` in the installer environment when you intentionally want to change
the mode.

---

## Model Management

```bash
# Show configured model from .env
ods model current

# List available tiers
ods model list

# Activate the tier GGUF if already downloaded
ods model swap T3
```

For Dashboard downloads, loading catalog models, and manual GGUF swaps, see
[MODEL-MANAGEMENT.md](MODEL-MANAGEMENT.md).

---

## Architecture

<a id="local-mode"></a>
<a id="cloud-mode-1"></a>
<a id="hybrid-mode-1"></a>
Portal and other enabled apps use their configured authenticated ODS route.
Local mode reaches the selected model server, cloud mode reaches remote APIs,
and hybrid mode configures local inference with remote fallback. Provider
ownership and the model switchboard determine the intermediate gateway.
See [Engine Provider Modes](architecture/ENGINE-PROVIDER-MODES.md).

## Files

| File | Purpose |
|------|---------|
| `config/litellm/local.yaml` | LiteLLM config for local mode |
| `config/litellm/cloud.yaml` | LiteLLM config for cloud mode |
| `config/litellm/hybrid.yaml` | LiteLLM config for hybrid mode |
| `scripts/mode-switch.sh` | Backend script for mode switching |
| `.env` | Stores `ODS_MODE`, `LLM_API_URL`, API keys |

---

## Data Safety

**All modes share the same data volumes:**
- `./data/open-webui/` -- Conversations, users
- `./data/qdrant/` -- Vector database
- `./data/models/` -- Downloaded GGUF models

**Switching modes preserves all data.** Only the LLM routing changes.

---

## Mode Comparison

| Feature | Local | Cloud | Hybrid |
|---------|-------|-------|--------|
| Model execution | Configured local engine | Remote provider | Local with remote fallback |
| Internet for inference | Not needed after provisioning | Required | Required for fallback |
| Remote credentials | Not needed for local inference | Required | Required for fallback |
| Hardware | GPU or sufficient CPU/RAM | No local model GPU needed | Local engine requirements |

Model quality and cost depend on the selected models. Local inference does not
make optional web search, connectors or workflows local-only.

## CLI Reference

```bash
# Mode commands
ods mode              # Show current mode
ods mode local        # Switch to local mode
ods mode cloud        # Switch to cloud mode
ods mode hybrid       # Switch to hybrid mode

# Model commands
ods model current     # Show current model
ods model list        # List available tiers
ods model swap T2     # Switch model tier

# Shorthand
ods m local           # Shorthand for mode local
```

---

## Troubleshooting

### Cloud mode: "No API keys found"
```bash
# Add your API keys to .env
ods config edit
# Add: ANTHROPIC_API_KEY=sk-ant-...
ods restart
```

### Local mode: llama-server won't start
```bash
# Check GPU status
nvidia-smi
# Check model is downloaded
ls -la data/models/*.gguf
# Check logs
ods logs llama-server
```

### Mode switch not taking effect
```bash
# Verify .env
grep ODS_MODE .env
grep LLM_API_URL .env
# Restart all services
ods restart
```

---

## Rollback

For a managed llama.cpp installation, restoring local mode can restore its
local routing:

```bash
ods mode local
ods restart
```

This is not a model, data or engine rollback. Recover configuration from a
reviewed backup when needed, and preserve native/vLLM provider endpoints.
