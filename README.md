
<div align="center">

# ODS

**Private AI on hardware you own.**

<a href="https://osmantic.com" target="_blank" rel="noopener noreferrer">
  <img src="ods/docs/images/osmantic-lockup.png" alt="Osmantic" width="800">
</a>

**Run a private AI server on Linux, Apple Silicon macOS, or Windows through WSL2.**

[![License: ODS: Apache-2.0 · Portal: ODS-only](https://img.shields.io/badge/License-ODS%3A%20Apache--2.0%20%C2%B7%20Portal%3A%20ODS--only-blue.svg)](ods/LICENSING.md)
[![GitHub Stars](https://img.shields.io/github/stars/Osmantic/ODS)](https://github.com/Osmantic/ODS)
[![Install source: main](https://img.shields.io/badge/install%20source-main%20%C2%B7%20development-orange)](ods/docs/RELEASE_CHANNELS.md)
[![Source version: 3.0.0](https://img.shields.io/badge/source%20version-3.0.0-blue)](ods/manifest.json)
[![Discord](https://img.shields.io/badge/Discord-Join-5865F2?logo=discord&logoColor=white)](https://discord.gg/4ntNp9MAwC)

</div>

<a id="why-ods"></a>

ODS (Osmantic Deployment System) sets up a local AI stack with one command. The installer detects your GPU, picks a model that fits it, generates credentials, and starts services that are already wired to each other, so you do not have to assemble model serving, chat, workflows, and search by hand.

A default Core install includes:

- **Local inference** on your GPU or CPU.
- **A dashboard** for models, services, GPU status, and setup.
- **Chat** through Portal on qualified hosts or Open WebUI elsewhere.
- **Local operations** with service authentication, secrets, and diagnostics.

Add optional features from the installer menu or the dashboard's Extensions page:

- **Voice, agents, and workflows** for listening, speaking, calling tools, and running automations, including n8n workflows.
- **RAG and search** for connecting local documents, private search, and retrieval workflows.
- **Image generation** with ComfyUI, running locally without sending prompts to a hosted API.
- **Privacy tools** such as Privacy Shield, plus observability and developer tools.

No cloud account or subscription needed! Local inference, stored chats, and files stay on your hardware. Web searches send queries to search providers, and cloud models or external integrations you enable send data to their configured services. [Privacy and security](#privacy-and-security) explains the network activity and controls.

For a tour of how the parts fit together, read the [Friendly Guide](ods/docs/architecture/HOW-ODS-SERVER-WORKS.md).

## Get started

> **Release status.** The commands below install `main`, an unsigned development branch that changes as fixes land. Its manifest reports version `3.0.0`, which is not a signed release. The historical `v3.0.0` tag is affected by [GHSA-vqpg-pvjj-4cmq](https://github.com/Osmantic/ODS/security/advisories/GHSA-vqpg-pvjj-4cmq) and is not recommended for deployment, and the [verified installer preview](ods/docs/VERIFIED_INSTALL_PREVIEW.md) has no qualified release yet. To inspect or pin what you install, see [Installer Trust](ods/docs/INSTALLER_TRUST.md) and [Release Channels](ods/docs/RELEASE_CHANNELS.md), and check the [security advisories](https://github.com/Osmantic/ODS/security/advisories) before choosing a ref. `ODS_REF` pins the payload checkout (branch, tag, or full commit SHA), but the hosted bootstrap script itself still comes from `main`.

| Platform | Status | Notes |
|---|---|---|
| Windows | Supported | Docker Desktop + WSL2, which the installer prepares |
| macOS | Supported | Apple Silicon only; native Metal inference with Docker services |
| Linux + NVIDIA | Supported | CUDA inference with llama.cpp or catalog-qualified vLLM |
| Linux + AMD Strix Halo | Supported | Vulkan; the primary managed platform |
| Linux + AMD discrete GPU | Experimental | Detected and routed to the AMD overlay, with no validated tier or model results yet |
| Linux + Intel Arc | Experimental | SYCL; pass `--tier ARC` or `--tier ARC_LITE` |

CI checks installer prerequisites in containers for common distributions, including Ubuntu, Debian, Fedora, Rocky, Arch, and openSUSE, but those checks are not full installs or GPU tests. The [Support Matrix](ods/docs/SUPPORT-MATRIX.md) and [Validation Matrix](ods/docs/releases/VALIDATION-MATRIX.md) show what has been tested on which distributions and hardware.

### Linux or macOS

```bash
curl -fsSL https://install.osmantic.com/ods.sh | bash
```

ODS needs Docker and Compose. On supported Linux distributions the installer can install missing prerequisites, including Docker. On macOS you need Apple Silicon (M1 or newer) with Docker Desktop installed and running. Inference runs natively with Metal while the supporting services run in Docker. See the [macOS Quickstart](ods/docs/MACOS-QUICKSTART.md).

### Windows

Open a normal PowerShell window (not "Run as administrator") and paste this block. Hardware virtualization must be enabled, and initial setup needs 40 GB of free disk space.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $odsSrc = Join-Path $env:TEMP ('ods-install-' + [guid]::NewGuid().ToString('N'))
    $odsZip = Join-Path $odsSrc 'ods-main.zip'
    New-Item -ItemType Directory -Path $odsSrc | Out-Null
    Invoke-WebRequest -UseBasicParsing 'https://github.com/Osmantic/ODS/archive/refs/heads/main.zip' -OutFile $odsZip
    Expand-Archive -LiteralPath $odsZip -DestinationPath $odsSrc
    $odsEntry = Join-Path $odsSrc 'ODS-main\install.ps1'
    if (-not (Test-Path -LiteralPath $odsEntry -PathType Leaf)) { throw 'The downloaded archive does not contain the ODS installer.' }
    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    & $odsEntry
}
```

Do not run the `curl ... | bash` command from PowerShell. Use the block above.

The installer offers to enable WSL2, install Docker Desktop, and set up Ubuntu 24.04, or it can reuse a qualified Ubuntu 24.04/26.04. It asks for elevation when Windows prerequisites need it and resumes after any required restart. Without winget, you install Docker Desktop yourself when prompted. ODS then installs inside Ubuntu with Portal and without Hermes, and later reruns keep Hermes if you have added it. To use a specific distribution, change the last line of the block to `& $odsEntry -Distro <name>` (names come from `wsl -l -v`).

NVIDIA GPUs need Windows driver 570 or newer and working GPU access inside WSL and Docker. On AMD, ODS runs a managed Windows `llama-server.exe` with Vulkan when its GPU and model checks pass, and falls back to CPU otherwise. See the [Windows Quickstart](ods/docs/WINDOWS-QUICKSTART.md) and the [WSL2 GPU guide](ods/docs/setup/WINDOWS-WSL2-GPU-GUIDE.md).

Existing native Windows installations are neither migrated nor deleted automatically, so read the [migration guidance](ods/docs/WINDOWS-TROUBLESHOOTING-GUIDE.md#existing-native-windows-installations) before switching. If this PC only needs image generation for a gateway running on another device, use the [standalone ComfyUI installer](ods/docs/setup/WINDOWS-COMFYUI-STANDALONE.md).

### After installation

| Interface | Default local URL | Availability |
|---|---|---|
| Dashboard | http://localhost:3001 | Stack control and setup |
| Portal | http://localhost:3001/pixel | Qualified Portal hosts |
| Open WebUI | http://localhost:3000 | Separate chat UI, when enabled |
| Dashboard API health | http://localhost:3002/health | Local API health check |
| LiteLLM API | http://localhost:4000/v1 | When enabled; uses `LITELLM_KEY` |

Portal is ODS's bundled conversational assistant. It runs on Apple Silicon macOS and on Linux hosts with Ubuntu 24.04/26.04 or Debian 12, systemd as PID 1, and an ODS-managed model route, which includes qualified WSL2 installs. Other supported hosts use Open WebUI and can add Hermes. See [Portal eligibility](ods/docs/PIXEL.md#linux-and-wsl2-eligibility).

Fresh qualified Core installs use Portal and can leave out Open WebUI. Linux keeps Open WebUI when you select voice, RAG, or proxy features that need it, and `--with-webui` adds it explicitly on Linux or macOS. Reruns preserve your existing selections.

To confirm the install works, open Portal (or Open WebUI on hosts without Portal) and send a message. A dashboard that loads does not prove the model is answering. The Windows installer prints the Portal URL and opens it for you, and the [Windows verification steps](ods/docs/WINDOWS-QUICKSTART.md#verify-portalpixel) cover what to check if it fails.

Applications can call containerized llama.cpp directly at `http://localhost:11434/v1` (set by `OLLAMA_PORT`). Native macOS Metal and Windows AMD model servers normally listen on port `8080`, and the Windows server requires its API key. vLLM has no direct host port, so use the authenticated gateway. Every port and binding default is listed in [`.env.example`](ods/.env.example).

### Updating

`ods update` refreshes the container images pinned by your installed version. It does not update the ODS source. To pick up source fixes, follow the [source update procedure](ods/SECURITY.md#updating-an-existing-installation). Existing native macOS Portal installations use their own [managed update path](ods/docs/PIXEL.md#native-macos-eligibility). Back up first, and do not use `--force` as an update command.

### Other install paths

<details>
<summary><b>Manual install (Linux)</b></summary>

```bash
git clone https://github.com/Osmantic/ODS.git
cd ODS/ods
./install.sh
```

</details>

<details>
<summary><b>macOS source install</b></summary>

Requires Apple Silicon (M1+) and Docker Desktop running.

```bash
git clone https://github.com/Osmantic/ODS.git ~/src/ODS
cd ~/src/ODS/ods
./install.sh
```

Clone outside `~/ods`. macOS disks are case-insensitive, so a clone at `~/ODS` would be the same folder as the default install directory.

From the install directory (`~/ods` by default), run `./ods-macos.sh status`. The script is installed there, not in the source checkout. See [Managing your stack](ods/docs/MACOS-QUICKSTART.md#managing-your-stack) for details.

</details>

<details>
<summary><b>Cloud mode (no local GPU)</b></summary>

From a source checkout (`cd ODS/ods`), select cloud inference through LiteLLM and add your provider API keys to `.env`:

```bash
./install.sh --cloud
```

</details>

<details>
<summary><b>Port conflicts</b></summary>

Each published port has an environment override listed in [`.env.example`](ods/.env.example). For example, on Linux from `ODS/ods`, with Open WebUI selected:

```bash
WEBUI_PORT=9090 ./install.sh --with-webui
```

</details>

<details>
<summary><b>Uninstall</b></summary>

Uninstalling removes the installation and its data, so back up anything you need first. On Linux, macOS, or Windows/WSL, open the matching terminal (Ubuntu on Windows) and run this from your runtime directory:

```bash
cd ~/ods
./ods-uninstall.sh --force
```

Removing a WSL installation does not unregister Ubuntu. [Uninstall WSL ODS](ods/docs/WINDOWS-QUICKSTART.md#uninstall-wsl-ods) lists the Windows model files and runtime artifacts that remain.

For a legacy native Windows installation only:

```powershell
$installDir = "$env:USERPROFILE\ods"
cd $installDir
.\ods.ps1 uninstall --force
```

If the runtime folder is incomplete and `.\ods.ps1` is missing, run the same command from a source checkout as `.\ods\installers\windows\ods.ps1 uninstall --force`. The uninstaller removes only resources it can verify belong to this installation, and `--force` does not override that check.

</details>

## What's in the box

Core supplies inference, model routing, the Dashboard and its API, and the chat interface your host supports. Everything else is optional, and what you can select depends on your platform and GPU backend:

| Area | Bundled services and integrations |
|---|---|
| Inference and chat | llama-server (llama.cpp), model-router, LiteLLM, Open WebUI, and vLLM as an alternative engine |
| Agents and automation | Portal, Hermes Agent, n8n, APE (Agent Policy Engine), OpenCode |
| Knowledge and search | TEI Embeddings, Qdrant, SearXNG, Perplexica, optional Brave Search API |
| Voice and creative | Whisper, Kokoro TTS, ComfyUI, Fooocus |
| Privacy and operations | Privacy Shield, Token Spy, Langfuse, Tailscale, ODS proxy |

A separate library adds recipes such as Aider, AnythingLLM, and Flowise through Dashboard → Extensions. A library listing does not mean the app is qualified on every platform.

<a id="hardware-auto-detection"></a>

## Hardware and model selection

The installer detects your hardware, assigns a tier, and picks a model and context size from the versioned [model catalog](ods/config/model-library.json). The pick is a fit estimate rather than a fixed hardware-to-model mapping. The selector may lower the context or choose another model to fit your memory, and a model that fits is not guaranteed to be fast or to suit every app.

Fresh native Linux NVIDIA installs can use vLLM when a catalog model fits one supported GPU with enough free memory (see the [managed vLLM guide](ods/docs/setup/VLLM-SETUP.md)). Other local installs run GGUF models on llama.cpp. On Linux, `--llm-backend llama-server` selects GGUF inference explicitly, and `MODEL_PROFILE=gemma4` prefers Gemma models over the default Qwen-leaning profile.

Hermes needs a 64K context. When memory cannot support that, the installer picks another model if it is allowed to, or keeps the context that fits and reports ODS Talk as unavailable.

Intel Arc support is experimental. Detection recognizes only some A-series cards, so pass `--tier ARC_LITE` or `--tier ARC` if yours is missed, and expect to prepare the SYCL image yourself. AMD discrete GPUs are detected but not yet validated. See the [Intel Arc guide](ods/docs/INTEL-ARC-GUIDE.md) and the [Support Matrix](ods/docs/SUPPORT-MATRIX.md).

### Bootstrap mode

On llama.cpp installs that still need to download their model, ODS lets you start chatting before the download finishes:

1. The installer downloads Qwen3.5 2B (about 1.3 GB) and starts it.
2. Core services come up and you can chat.
3. The full model for your hardware downloads in the background.
4. Once the download is verified, ODS restarts the model server on the full model. Requests in flight during the restart need a retry.

The small model is enough to try things out, though its size limits agent work. Bootstrap is skipped offline, in cloud mode, with vLLM, and for host-native Windows model routes. To skip it yourself, run `./install.sh --no-bootstrap`.

### Switching models

**Dashboard → Models** shows which models fit your hardware and which apps they work with, downloads verified model files, and activates the one you choose. If activation fails, ODS can restore the previous model, but an outcome it cannot confirm is left pending for recovery.

For llama.cpp tiers, the CLI offers:

```bash
ods model current              # Configured model and tier (not a live inference probe)
ods model list                 # Tier-map choices and local download markers
ods model swap T3              # Activate an already-downloaded tier model through the host agent
```

To use your own single-file GGUF, copy it into the installation's model store (normally `data/models/`, or the registered Windows store for Windows AMD) and load it from Models. Rerunning the Linux installer keeps a valid active model unless you pass `--reselect-model`. See [Model management](ods/docs/MODEL-MANAGEMENT.md) for limits and recovery.

## Extensibility

Optional Docker services are defined by a `manifest.yaml` and a Compose fragment. The dashboard, CLI, and health checks read the manifests from a shared registry.

```
extensions/services/
  my-service/
    manifest.yaml       # Metadata: name, port, health endpoint, GPU backends
    compose.yaml        # Enabled Docker Compose fragment
    compose.nvidia.yaml # Optional backend-specific layer
```

```bash
ods enable my-service     # Select it; follow any build instructions
ods start my-service      # Launch it
ods disable my-service    # Disable it
ods list                  # List registered services
```

`ods enable` and `ods disable` manage optional Docker services only. Core services and host-managed runtimes have their own lifecycle. The [extension guide](ods/docs/development/EXTENSIONS.md) covers the manifest schema, and [Installer architecture](ods/docs/architecture/INSTALLER-ARCHITECTURE.md) explains how the installer is put together.

<a id="ods-cli"></a>

## The `ods` CLI

```bash
ods status                # Health checks and GPU status
ods list                  # All services and their state
ods logs llm              # Tail logs (aliases: llm, stt, tts)
ods restart llm           # Restart the active inference service
ods restart               # Restart the stack
ods start                 # Start the stack
ods stop                  # Stop the stack

ods mode cloud            # Switch to cloud APIs through LiteLLM
ods mode local            # Switch back to local inference
ods mode hybrid           # Local primary, cloud fallback

ods enable n8n            # Select an extension; ods start n8n launches it
ods disable whisper       # Disable one

ods config show           # View .env (secrets masked)
ods preset save gaming    # Snapshot the current config
ods preset load gaming    # Restore it; run ods start to apply
```

Cloud and hybrid modes need provider keys, and mode changes take effect after `ods restart`. vLLM stays local-only, and installer-managed external model routes must be changed through the installer.

## Privacy and security

ODS collects no telemetry. Local inference and your stored chats and documents stay on your hardware. Web searches send queries to search providers, and cloud models or external integrations you enable send data to their services. Installing ODS and downloading models or services requires network access, and ODS checks GitHub for releases unless you set `DISABLE_UPDATE_CHECK=true`. The [Privacy FAQ](ods/FAQ.md#is-my-data-private) covers each connection.

Published service ports bind to loopback by default, including the Dashboard (`3001`) and Dashboard API (`3002`). A separate Dashboard listener on `3011` requires sign-in for remote access, and the Linux host agent listens on the Docker bridge so containers can reach it. Credentials are generated during installation and stored locally. Exposing services on your LAN or routing to the cloud happens only when you choose it.

Report vulnerabilities through the [security policy](ods/SECURITY.md) rather than a public issue.

## Documentation

| Guide | Contents |
|---|---|
| [Quickstart](ods/QUICKSTART.md) | Step-by-step install and troubleshooting |
| [Docs index](ods/docs/README.md) | Task-based navigation across all guides |
| [Support Matrix](ods/docs/SUPPORT-MATRIX.md) | Platform and GPU support status |
| [Portal runtime](ods/docs/PIXEL.md) | Eligibility, licensing boundary, architecture, tools, security, rollback |
| [Model management](ods/docs/MODEL-MANAGEMENT.md) | GGUF discovery, verified imports, switching, recovery |
| [Offline and mirroring](ods/docs/operations/OFFLINE_AND_MIRRORING.md) | Pinning, mirroring, and preserving release artifacts |
| [Extensions](ods/docs/development/EXTENSIONS.md) | How to add custom services |
| [Installer architecture](ods/docs/architecture/INSTALLER-ARCHITECTURE.md) | How the modular installer works |
| [Changelog](ods/CHANGELOG.md) | Version history |
| [FAQ](ods/FAQ.md) | Common questions and configuration |

## Contributing and support

- **Found a bug?** [Open an issue](https://github.com/Osmantic/ODS/issues) with your platform, ODS revision, model and backend, what you expected, what happened, and how to reproduce it. Redact credentials and private conversations.
- **Want to contribute?** Read [CONTRIBUTING.md](CONTRIBUTING.md), keep changes focused, and run the checks for the area you touched.
- **Adding an extension?** Follow the [extension guide](ods/docs/development/EXTENSIONS.md) and preserve upstream licenses and artifact verification.
- **Need help?** Join the [ODS Discord](https://discord.gg/4ntNp9MAwC).

<a id="repository-layout"></a>

The repository root holds this README, the installers, the security policy, and CI workflows. The product itself lives in `ods/`, with topic guides under `ods/docs/`.

<a id="wall-of-heroes"></a>

Credits, upstream acknowledgements, and contributor history live in [CONTRIBUTORS.md](CONTRIBUTORS.md).

## License

Original ODS code is licensed under [Apache-2.0](LICENSE).

The bundled Portal runtime has a separate license allowing use, modification, and redistribution within ODS, including commercial use and ODS forks. Using the runtime as a standalone product or integrating it into another product requires separate permission.

Third-party components and model weights retain their own licenses. See [Licensing](ods/LICENSING.md) and [Portal runtime license](ods/vendor/pixel/LICENSE.md).

---

<div align="center">

*Built by [Osmantic](https://github.com/Osmantic) and contributors.*

</div>
