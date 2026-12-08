# ODS V3

> **Release channel:** the install commands on this page fetch development `main`, which is not signed. A signed-source path is staged in [Verified Install Preview](docs/VERIFIED_INSTALL_PREVIEW.md); it is not active until the first eligible immutable release is published, and historical `v3.0.0` is not eligible.

**Osmantic Deployment System**

Try it, share feedback, and help us improve the experience. See the
[V3 release notes](docs/history/records/RELEASE_NOTES_3.0.0.md) for the historical snapshot and
[Release Channels](docs/RELEASE_CHANNELS.md) for current channel guidance.

[![License: ODS: Apache-2.0 · Portal: ODS-only](https://img.shields.io/badge/License-ODS%3A%20Apache--2.0%20%C2%B7%20Portal%3A%20ODS--only-blue.svg)](LICENSING.md)
[![Docker](https://img.shields.io/badge/Docker-Required-2496ED?logo=docker)](https://docs.docker.com/get-docker/)
[![NVIDIA](https://img.shields.io/badge/NVIDIA-GPU%20Accelerated-76B900?logo=nvidia)](https://developer.nvidia.com/cuda-toolkit)
[![AMD](https://img.shields.io/badge/AMD-Strix%20Halo%20Vulkan-ED1C24?logo=amd)](docs/SUPPORT-MATRIX.md)
[![n8n](https://img.shields.io/badge/n8n-Workflows-FF6D5A?logo=n8n)](https://n8n.io)

**Your local AI stack.** ODS installs and manages models, a browser interface and optional services on supported hardware.

Pixel source ships inside ODS with an ODS-only use and distribution grant;
other ODS code remains Apache-2.0. See [Licensing](LICENSING.md) for the
boundary and third-party notices.

---

## Platform Support

> | Platform | Status |
> |----------|--------|
> | **Linux** (NVIDIA + AMD Strix Halo) | **Supported** — install and run today; Intel Arc is experimental |
> | **macOS** (Apple Silicon) | **Supported** — install and run today |
> | **Windows** (NVIDIA + AMD) | **Supported** — install and run today |
>
> All three platforms have one-command installers. See [`docs/SUPPORT-MATRIX.md`](docs/SUPPORT-MATRIX.md) for each platform's support status and validation limits.

See [`docs/SUPPORT-MATRIX.md`](docs/SUPPORT-MATRIX.md) for current platform status and validation limits.
Launch-claim guardrails: [`docs/PLATFORM-TRUTH-TABLE.md`](docs/PLATFORM-TRUTH-TABLE.md)
Known-good version baselines: [`docs/KNOWN-GOOD-VERSIONS.md`](docs/history/records/KNOWN-GOOD-VERSIONS.md)

## Installer Evidence

- Run simulation suite: `bash scripts/simulate-installers.sh`
- Output artifacts:
  - `artifacts/installer-sim/summary.json`
  - `artifacts/installer-sim/SUMMARY.md`
- CI uploads these artifacts on each PR via `.github/workflows/test-linux.yml`
- One-command maintainer gate: `bash scripts/release-gate.sh`

---

<a id="5-minute-quickstart"></a>
## Quickstart

> **Prerequisites:** Docker with Compose on Linux/macOS, Apple Silicon for macOS, and WSL2 with Docker Desktop for Windows. The Linux installer can prepare missing prerequisites on supported distributions. See [Quick Start](QUICKSTART.md).

```bash
# One-line install for Linux/macOS shells
curl -fsSL https://install.osmantic.com/ods.sh | bash
```

The hosted endpoint proxies the current bootstrap from repository `main`.
Reviewed merges reach it automatically after edge-cache refresh. `ODS_REF` selects a compatible repository checkout. See
[Installer Trust](docs/INSTALLER_TRUST.md) to inspect the script or install an
audited commit manually; no release has qualified for the verified channel yet.

Do not run the `curl ... | bash` installer from Windows PowerShell. Use the
Windows PowerShell installer below.

Or manually:

```bash
git clone https://github.com/Osmantic/ODS.git ~/src/ODS
cd ~/src/ODS
./install.sh
```

On macOS, keep the clone out of `~/ODS`: the disk is case-insensitive, so that
is the same folder as the default install directory `~/ods`.

On Linux, the Core Only and API-only gateway choices skip the optional Node.js,
Claude Code, and Codex CLI install. Use `./install.sh --with-devtools` to add
those host tools; `--no-devtools` skips future installs without removing any
existing binaries. The Custom menu offers the same separate choice.

The installer auto-detects your GPU, picks the right model, generates secure passwords, and starts everything. Open the address it prints when it finishes: **http://localhost:3001** for the ODS Dashboard and Portal, or **http://localhost:3000** for Open WebUI on hosts that use it.

On Linux Docker installs using llama.cpp, llama-server is exposed to the host on **http://localhost:11434** (`OLLAMA_PORT`) and runs on `8080` inside Docker. Use `llama-server:8080` only from other containers on the ODS network. macOS native Metal and the Windows AMD `llama-server.exe` use **http://localhost:8080** unless overridden; the Windows server requires its API key. Managed vLLM has no host inference port; apps use the configured ODS gateway. See [vLLM setup](docs/setup/VLLM-SETUP.md).

To use a model server you already run, such as Ollama, LM Studio or Lemonade
Server, install with `--external-llm-url` and the related options; see
[Can ODS reuse a model already running in Ollama or LM Studio?](docs/FAQ.md#can-ods-reuse-a-model-already-running-in-ollama-or-lm-studio).
Installs made with the retired `--use-existing-lemonade` option move to that
route when the installer runs again; see
[AMD GPUs now run on llama.cpp](docs/operations/MIGRATION-LEMONADE-TO-LLAMACPP.md).

### Instant Start (Bootstrap Mode)

Eligible llama.cpp installs use **bootstrap mode** to start before a larger model arrives. It is skipped for an available target, offline/cloud mode, managed vLLM and the host-native Windows route:

1. It starts Qwen3.5 2B (about 1.3 GB) as soon as the core services are up
2. You can chat while the full model for your hardware downloads in the background
3. Once that download is verified, ODS restarts the model server on the full model
4. Use the Dashboard **Models** page to download and load other catalog models

Hermes-enabled installs keep this fast-start path: the bootstrap model runs at a
64K context floor so the agent can start cleanly, then the background full-model
swap keeps the tier selector's chosen context for the full model. On capable
tiers that may still be 128K; constrained tiers stay at the smaller selected
context instead of being forced higher.

Curated and Hugging Face GGUF discovery, verified imports, switching, and recovery: [docs/MODEL-MANAGEMENT.md](docs/MODEL-MANAGEMENT.md)

To skip bootstrap and wait for the full model: `./install.sh --no-bootstrap`

### macOS (Apple Silicon)

> **Prerequisite:** Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and make sure it is running before you start.

```bash
./install.sh    # Auto-detects chip, launches Metal-accelerated inference + Docker services
```

llama-server uses native Metal inference. Pixel and managed host helpers also run natively; Dashboard, ingress, sandbox and supporting services run in Docker. See [`docs/MACOS-QUICKSTART.md`](docs/MACOS-QUICKSTART.md) for details.

### Windows (NVIDIA + AMD)

> **Prerequisite:** Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) with WSL2 backend and make sure it is running before you start.

Use the [Windows Quickstart](docs/WINDOWS-QUICKSTART.md#start-in-windows-powershell)
for the maintained PowerShell command and prerequisite checks.

The Windows entry point guides Ubuntu/WSL2 preparation and requires Pixel. Fresh
installs disable Hermes; reruns preserve an added Hermes selection. Start in normal PowerShell; feature preparation may request
administrator approval and a restart. The runtime lives at `~/ods` inside Ubuntu;
manage it there with `ods status` (or `./ods-cli status`). Docker Desktop must expose Docker/Compose
to that distribution. Existing native Windows installations are not migrated.

See [`docs/WINDOWS-QUICKSTART.md`](docs/WINDOWS-QUICKSTART.md) for details.

### Fresh reinstall with cached models

On Linux, WSL, or native macOS, `get-ods.sh --force --keep-models` replaces an
existing ODS installation while retaining `data/models` and the Hugging Face
import records that describe those files (`data/model-imports.json`). All other
installation data, configuration, and runtime files are replaced. Without `--keep-models`,
`--force` keeps its normal full cleanup behavior. The option requires an
identified existing installation and is consumed by the bootstrap, not `install.sh`.

Preservation temporarily uses a `.models-backup` directory next to the
installation (for example `~/ods.models-backup`); an existing backup, a legacy
`~/.ods-models-backup`, or a symlink conflict blocks replacement. Resolve that backup manually before retrying.
If moving the models fails, remaining files stay in the original model directory
and/or the backup for recovery. Restored models follow the ordinary installer
validation and download path; retention does not itself verify their contents.

### Uninstall

Linux/macOS, or inside Ubuntu on Windows/WSL:

```bash
cd ~/ods
./ods-uninstall.sh --force
```

Legacy native Windows installations only:

```powershell
$installDir = "$env:USERPROFILE\ods"
cd $installDir
.\ods.ps1 uninstall --force
```

Use `--keep-data` or `--keep-models` if you want to preserve local state.
On Linux and macOS, `--keep-data` keeps the `data` folder, the backups in
`.backups/`, the `presets/` folder, and the update snapshots in `~/.ods`.
It still deletes `.env` (your settings and generated secrets) and `config/`.
If you plan to reinstall over the kept data, copy those somewhere safe first
and put `.env` back before running the installer; without it, the installer
generates new secrets.

On Linux and macOS, `--keep-models` moves models, and the Hugging Face import
records that describe them (`model-imports.json`), to `<install>.models-backup`
(for example `~/ods.models-backup`). A later install does not automatically
restore a backup left by a standalone uninstall. After reinstalling, recover
needed models into `data/models` (and `model-imports.json` into `data`) without
overwriting existing files. Verify
the recovered models before deleting the backup, or move the backup aside;
the next `--keep-models` uninstall stops while it exists.
This is separate from `get-ods.sh --force --keep-models`, which restores the
backup it creates during that reinstall and refuses a pre-existing backup.

If a
Windows runtime is partial and `.\ods.ps1` is missing, run the cleanup from a
source checkout with `.\ods\installers\windows\ods.ps1 uninstall --force`.

---

## What's Included

The bundled registry has **31 service manifests**; the optional library has
**170 entries**. This is a component overview, not the Core install list.

| Component | Purpose | Port | Backend |
|-----------|---------|------|---------|
| **llama-server** | LLM inference engine | Linux Docker: 11434 host / 8080 container; native macOS/Windows: 8080 host | Core GPU backend |
| **vLLM** | Catalog-selected engine on eligible native Linux NVIDIA hosts | Internal 8000; no host port | Alternative managed engine |
| **Open WebUI** | Alternative browser chat interface | 3000 when enabled | Optional alongside Portal; default on other hosts |
| **Dashboard** | System status, GPU metrics, service health | 3001 | Core |
| **Dashboard API** | Backend API for dashboard | 3002 | Core |
| **LiteLLM** | Authenticated model API gateway | 4000 | Core |
| **Token Spy** | Token usage monitor | 3005 | Recommended |
| **SearXNG** | Self-hosted web search | 8888 | Recommended |
| **Portal** | Conversational assistant in Dashboard on qualified Linux/WSL2 and native macOS | Dashboard `/pixel` on 3001 | Core feature on qualified hosts |
| **Hermes Agent** | Independent general-purpose agent | 9120 via auth proxy; 9119 internal | Optional |
| **APE** | Agent Policy Engine for policy/audit controls | 7890 | Optional |
| **OpenCode** | Browser IDE / coding assistant | 3003 | Optional host service |
| **Perplexica** | Deep research engine | 3004 | Optional |
| **Brave Search** | Paid Brave Search API bridge | 8585 | Optional |
| **n8n** | Workflow automation | 5678 | Optional |
| **Qdrant** | Vector database for RAG | 6333 / 6334 gRPC | Optional |
| **TEI Embeddings** | Text embeddings for RAG | 8090 | Optional |
| **Whisper** | Speech-to-text | 9000 | Optional |
| **Kokoro** | Text-to-speech | 8880 | Optional |
| **Privacy Shield** | PII protection for API calls | 8085 | Optional |
| **Langfuse** | LLM observability and tracing | 3006 | Optional |
| **ComfyUI** | Image generation | 8188 | Optional GPU service |
| **Memory Shepherd** | Agent memory lifecycle management | — | Host/systemd helper |

On a fresh Linux host qualified for Pixel, the standard installer with default feature choices selects Portal chat and skips the Open WebUI image. Existing installations keep their saved WebUI choice. Use `--with-webui` during installation or add Open WebUI later from the Extensions Library. Hosts without a qualified Pixel runtime, and installs that select voice, RAG, or the LAN proxy, keep WebUI so those journeys remain available.

## Hardware Tiers

The installer **automatically detects your GPU**, assigns a hardware tier, then uses the versioned catalog selector to choose the best installable GGUF for the detected memory envelope. Linux and macOS call `scripts/select-model.py`; Windows uses the PowerShell selector in `installers/windows/lib/tier-map.ps1`. Both read `config/model-library.json`, and the final choice is written to `.env` as `LLM_MODEL`, `GGUF_FILE`, `MAX_CONTEXT`, and `MODEL_RECOMMENDATION_*`.

`MODEL_PROFILE=qwen` is the default non-Gemma catalog profile. The selector ranks installable models by a curated priority for the memory class (discrete GPU, unified memory or CPU), prefers a model that fits at the 64K context Hermes needs, and checks fit with a memory estimate built from each model's attention layout; file size only breaks ties. `MODEL_PROFILE=gemma4` and `MODEL_PROFILE=auto` are also supported where the tier map has Gemma 4 GGUFs available. When Hermes is enabled and the pick is below 64K, the installers re-check the fit at 64K before raising it, pick a model that fits at 64K when the installer chose the model, and otherwise keep the context that fits and report that ODS Talk is unavailable. A Dashboard model switch uses the same rule.

Large-context tiers still use 128K where the selected tier/model supports it.

See the [catalog targets](../README.md#hardware-and-model-selection) and
[Hardware Sizing](docs/setup/HARDWARE-GUIDE.md) for memory policy. Fresh native Linux
NVIDIA installs can select the [managed vLLM engine](docs/setup/VLLM-SETUP.md) instead
of GGUF inference when one GPU meets its catalog requirements.

<a id="amd-strix-halo-unified-memory"></a>
<a id="nvidia-discrete-gpu"></a>
<a id="apple-silicon-unified-memory-metal"></a>
<a id="intel-arc-linux-sycl"></a>
Linux NVIDIA, AMD Strix Halo, Windows/WSL2 and Apple Silicon have supported
paths. Intel Arc is experimental; AMD discrete GPUs require validation.
These support states are separate from installer model-sizing tiers. See [Support Matrix](docs/SUPPORT-MATRIX.md).

## Architecture

<a id="amd-strix-halo-platform-selected-accelerated-backend"></a>
<a id="nvidia-llama-server--cuda"></a>
Dashboard serves Portal on eligible hosts. Open WebUI is optional alongside
Portal and remains the chat interface elsewhere. LiteLLM and model-router route
enabled apps to the configured local or explicitly selected remote model.

Linux composes the base stack, GPU/engine overlays and enabled extension
fragments. macOS uses native Metal inference and native Pixel with Docker
supporting services. The recommended Windows installer runs the stack in
Ubuntu/WSL2; AMD inference runs in an authenticated native Windows process.

Use `ods` lifecycle commands so the compose resolver preserves this topology.
See [Engine Provider Modes](docs/architecture/ENGINE-PROVIDER-MODES.md) and
[Compose Resolver Contracts](docs/architecture/COMPOSE_RESOLVER_CONTRACTS.md).

## Modding & Customization

### Extension Services

Each bundled service has a manifest and compose fragment under
`extensions/services/`. Match the manifest schema, feature flag, dependencies
and supported backends; the registry then exposes it to compose, CLI, Dashboard
and health checks. Enable it and start it explicitly:

```
extensions/services/
  my-service/
    manifest.yaml      # Service metadata, aliases, category
    compose.yaml       # Docker Compose fragment (auto-merged)
```

```bash
ods enable my-service    # Persist enablement and refresh compose selection
ods start my-service     # Start the enabled service
ods disable my-service   # Disable it
ods list                 # See all services and status
```

Full guide: [docs/EXTENSIONS.md](docs/development/EXTENSIONS.md)

### Installer Architecture

The installer uses focused library modules, a shared service registry, and
14 ordered phase files. The architecture doc also maps the generated config writers
that have to stay in sync across Linux, macOS, Windows, bootstrap upgrades, and
host-agent model activation.
Want to add a hardware tier, swap the theme, or skip a phase? Start with the
module that owns that behavior, then check the generated-config writer map
before shipping.

```
installers/lib/       # Pure function libraries (colors, GPU detection, tier mapping)
installers/phases/    # Sequential install steps (01-preflight through 13-summary)
install-core.sh       # Orchestrator that sources the libraries and runs the phases
```

Module headers describe purpose, expected inputs, provided functions and modder notes.

Full guide with copy-paste recipes: [docs/INSTALLER-ARCHITECTURE.md](docs/architecture/INSTALLER-ARCHITECTURE.md)

## Configuration

The installer generates `.env` automatically. Key settings:

```bash
# NVIDIA
LLM_MODEL=qwen3.5-27b                     # Example catalog-selected model
CTX_SIZE=32768                             # Context window
MODEL_PROFILE=qwen                         # qwen, gemma4, or auto
OLLAMA_PORT=11434                          # Host API port for llama-server

# AMD Strix Halo
LLM_MODEL=qwen3.6-35b-a3b                 # Catalog-selected; varies by RAM/arch
CTX_SIZE=131072                            # Context window
GPU_BACKEND=amd                            # Set automatically by installer

# Advanced llama-server tuning
LLAMA_ARG_FLASH_ATTN=auto                  # auto, on, or off
LLAMA_ARG_CACHE_TYPE_K=f16                 # f16 or q8_0
LLAMA_ARG_CACHE_TYPE_V=f16                 # f16 or q8_0
# LLAMA_ARG_N_CPU_MOE=25                   # Optional MoE-only CPU expert offload
# LLAMA_SPEC_TYPE=none                     # Turn off the NVIDIA/CPU ngram-mod default
# LLAMA_ARG_SPEC_TYPE=draft-mtp            # Optional MTP speculative decoding
# LLAMA_ARG_SPEC_DRAFT_N_MAX=3             # Optional MTP draft token cap
```

## ods-cli

The `ods` CLI is the primary management tool. It's installed automatically at `~/ods/ods-cli` and can be symlinked to your PATH.

```bash
# Service management
ods status              # Health checks + GPU status
ods list                # Show all services and their state
ods logs <service>      # Tail logs (accepts aliases: llm, stt, tts)
ods restart [service]   # Restart one or all services
ods start               # Start the stack
ods stop                # Stop the stack

# LLM mode switching (managed vLLM stays local)
ods mode                # Show current mode (local/cloud/hybrid)
ods mode cloud          # Switch to cloud APIs via LiteLLM
ods mode local          # Switch to the configured local engine
ods mode hybrid         # Local primary, cloud fallback

# Model management (local mode)
ods model current       # Show configured model from .env
ods model list          # List tier-map defaults, not the full catalog
ods model swap T3       # Activate the tier GGUF if already downloaded

# Extensions
ods enable n8n          # Enable an extension
ods start n8n           # Start it
ods disable whisper     # Disable an extension

# Configuration
ods config show         # View .env (secrets masked)
ods config edit         # Open .env in editor
ods preset save <name>  # Snapshot current config
ods preset load <name>  # Restore a saved preset
```

Full mode-switching documentation: [docs/MODE-SWITCH.md](docs/MODE-SWITCH.md)
Model discovery, verified Hugging Face imports, switching, and recovery: [docs/MODEL-MANAGEMENT.md](docs/MODEL-MANAGEMENT.md)

## Showcase & Demos

```bash
# Interactive showcase (requires running services)
./scripts/showcase.sh

# Offline demo mode (no GPU/services needed)
./scripts/demo-offline.sh

# Run integration tests
./tests/integration-test.sh
```

## Useful Commands

```bash
# ods-cli handles compose flags automatically (works on AMD and NVIDIA)
ods status                     # Check all services
ods list                       # See available services and status
ods logs llm                   # Watch llama-server logs (alias: llm)
ods logs stt                   # Watch Whisper logs (alias: stt)
ods restart whisper            # Restart a service
ods enable n8n                 # Enable an extension
ods disable comfyui            # Disable an extension
ods stop                       # Stop everything
ods start                      # Start everything

# Management scripts
./scripts/llm-cold-storage.sh --status   # Check model hot/cold storage
ods mode                               # Show current mode
```

## Comparison

ODS supplies hardware-aware model selection, verified downloads, service
configuration, lifecycle commands and an extension catalog around the underlying
model servers and applications. See [Why ODS?](../README.md#why-ods) for the
practical overview.

## Troubleshooting FAQ

**llama-server won't start / OOM errors**
- Inspect fit and lower the model or context through Dashboard → Models.
- Hermes needs 64K; a smaller safe context may leave ODS Talk unavailable.
- For managed vLLM, use [vLLM setup](docs/setup/VLLM-SETUP.md) instead of GGUF tuning.

**Model not ready on first boot**
- Model downloads and runtime compilation can take time; inspect `ods status` and `ods logs llm`.
- A background GGUF upgrade has a separate `logs/model-upgrade.log`.

**Open WebUI shows a connection error**
- Inspect the configured model route and service health. Container llama-server
  normally uses host `11434`; native endpoints differ and Windows AMD requires
  authentication. vLLM has no host inference port.
- Follow [post-install checks](docs/setup/POST-INSTALL-CHECKLIST.md) for the installed path.

**Port already in use**
- Choose an unused service port in `.env`, such as `WEBUI_PORT=9090`, then restart.
- Inspect the conflict with `lsof -i :3000`; keep `3001` for the Dashboard.

**Docker permission denied**
- Add yourself to the docker group: `sudo usermod -aG docker $USER`
- Log out and back in for it to take effect

**WSL: GPU not detected**
- Install NVIDIA drivers on Windows (not inside WSL)
- Verify with `nvidia-smi` inside WSL
- Ensure Docker Desktop has WSL integration enabled

**AMD Strix Halo: llama-server won't start**
- Check GGUF model exists: `ls -lh data/models/*.gguf`
- Watch logs: `ods logs llama-server`
- Verify the GPU render node: `ls /dev/dri/renderD128`. The ROCm image (`AMD_INFERENCE_BACKEND=rocm`) also needs `/dev/kfd`
- Leave `HSA_OVERRIDE_GFX_VERSION` unset unless the installer set it: the default Vulkan image ignores it, and the ROCm image is built for Strix Halo (gfx1151)

**AMD: "missing tensor" errors**
- Use upstream llama.cpp GGUF files (from `unsloth/` on HuggingFace)
- Ollama's GGUF format has incompatible tensor naming for qwen3next architecture
- Do NOT use Ollama blob files with llama-server

---

## Documentation

- [docs/README.md](docs/README.md) — **Full documentation index** (start here)
- [BUILD-ON-ODS-SERVER.md](docs/development/BUILD-ON-ODS-SERVER.md) — Forking, custom editions, extension templates, and downstream validation
- [QUICKSTART.md](QUICKSTART.md) — Detailed setup guide
- [HEADLESS-SETUP.md](docs/setup/HEADLESS-SETUP.md) — QR onboarding, first-boot setup, AP mode, mDNS, and local agent access
- [MODEL-MANAGEMENT.md](docs/MODEL-MANAGEMENT.md) — Curated and Hugging Face GGUF discovery, verified imports, switching, and recovery
- [HARDWARE-GUIDE.md](docs/setup/HARDWARE-GUIDE.md) — Memory, disk and platform requirements
- [EXTENSIONS.md](docs/development/EXTENSIONS.md) — Add services, manifests, dashboard plugins
- [INSTALLER-ARCHITECTURE.md](docs/architecture/INSTALLER-ARCHITECTURE.md) — Modding the installer
- [INTEGRATION-GUIDE.md](docs/INTEGRATION-GUIDE.md) — Connect your apps
- [SECURITY.md](SECURITY.md) — Security best practices
- [CHANGELOG.md](CHANGELOG.md) — Version history

## Acknowledgments

ODS exists because of the incredible people, projects, and communities that make open-source AI possible. We are grateful to every contributor, maintainer, and tinkerer whose work powers this stack.

Thanks to [lhl](https://github.com/lhl) for [strix-halo-testing](https://github.com/lhl/strix-halo-testing) — the foundational Strix Halo AI research and rocWMMA performance work that the broader community builds on.

### Projects that make ODS possible

*   [llama.cpp (ggerganov)](https://github.com/ggml-org/llama.cpp) — LLM inference engine
*   [Qwen (Alibaba Cloud)](https://github.com/QwenLM/Qwen) — Default language models
*   [Open WebUI](https://github.com/open-webui/open-webui) — Chat interface
*   [ComfyUI](https://github.com/comfyanonymous/ComfyUI) — Image generation engine
*   [SDXL Lightning (ByteDance)](https://huggingface.co/ByteDance/SDXL-Lightning) — Image generation model
*   [AMD ROCm](https://github.com/ROCm/ROCm) — GPU compute platform
*   [Strix Halo Testing (lhl)](https://github.com/lhl/strix-halo-testing) — Foundational Strix Halo AI research and rocWMMA optimizations
*   [n8n](https://github.com/n8n-io/n8n) — Workflow automation
*   [Qdrant](https://github.com/qdrant/qdrant) — Vector database
*   [SearXNG](https://github.com/searxng/searxng) — Privacy-respecting search
*   [Perplexica](https://github.com/ItzCrazyKns/Perplexica) — AI-powered search
*   [LiteLLM](https://github.com/BerriAI/litellm) — LLM API gateway
*   [Kokoro FastAPI (remsky)](https://github.com/remsky/Kokoro-FastAPI) — Text-to-speech
*   [Speaches](https://github.com/speaches-ai/speaches) — Speech-to-text
*   [Strix Halo Home Lab](https://strixhalo-homelab.d7.wtf/) — Community knowledge base

### Community Contributors

For the full contributor list with detailed credits, see the [Wall of Heroes](../README.md#wall-of-heroes) in the root README.

If we missed anyone, [open an issue](https://github.com/Osmantic/ODS/issues). We want to get this right.

---

## License

ODS code is Apache-2.0 except the bundled Pixel source, which has a separate
ODS-only use and distribution grant. See [Licensing](LICENSING.md),
[LICENSE](LICENSE), and [Pixel's license](vendor/pixel/LICENSE.md).

---

*Built by [The Collective](https://github.com/Osmantic/ODS) — Android-17, Todd, and friends*
