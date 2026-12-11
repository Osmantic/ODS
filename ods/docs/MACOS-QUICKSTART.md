# ODS macOS Quickstart

> **Release channel:** the install commands on this page fetch development `main`, which is not signed. A signed-source path is staged in [Verified Install Preview](VERIFIED_INSTALL_PREVIEW.md); it is not active until the first eligible immutable release is published, and historical `v3.0.0` is not eligible.

> **Status: Supported**
>
> The macOS installer runs end-to-end on Apple Silicon. A fresh install starts with Core chat, Portal, the LiteLLM gateway, and Metal-accelerated inference; optional applications are selected separately.

---

## Prerequisites

- **Apple Silicon** Mac (M1, M2, M3, M4 or later)
- **Docker Desktop** with Compose v2 installed and running
- **16 GB+ unified memory** recommended (8 GB minimum)
- **Free disk for the selected model and Docker images**; large models require substantially more than 20 GB

---

## Install

```bash
git clone https://github.com/Osmantic/ODS.git ~/src/ODS
cd ~/src/ODS/ods
./install.sh
```

Clone outside your home folder's `ods` path: macOS disks are case-insensitive,
so a clone at `~/ODS` is the same folder as the default install directory
`~/ods`, and the installer refuses to install into its own checkout.

The clone tracks `main`, as the hosted installer does. Back up existing
configuration and data before updating. Existing native
Pixel installations use the managed native update/migration path; the base
installer intentionally stops instead of overwriting protected runtime state.

The installer will:

1. **Detect your chip** — identifies Apple Silicon variant and unified memory
2. **Pick the right model** — selects a catalog model and context that fit the memory policy
3. **Download llama-server** — native macOS arm64 binary with Metal support
4. **Download your model** — GGUF file sized for your hardware
5. **Start Core Docker services** — chat UI, Dashboard, and LiteLLM gateway; search, workflows, voice, and other extras are opt-in
6. **Activate native Pixel** — use the public bundled source, with the gateway and managed helpers on macOS and ingress/sandbox services in Docker
7. **Install OpenCode if selected** — browser-based AI coding IDE on port 3003

OpenCode is omitted on a fresh Core Only or noninteractive install. Select
Full Stack, pass `--opencode`, or pass `--all` to add it. An existing loaded ODS
OpenCode LaunchAgent stays selected on a normal rerun. `--no-opencode` disables
future login starts while keeping the binary, config, and current session.

Fresh interactive Enter and unattended installs select Core. With native Portal,
Pixel uses its keyless `parallel-free` search provider, so Core does not start
Token Spy or SearXNG. LiteLLM remains available to the chat UI and Portal.
Select Full Stack or pass `--recommended` to add the optional support bundle;
Perplexica and other selected search consumers also bring in SearXNG. Existing
installations keep their previous default posture, and the native Pixel guard
requires the managed update path for an already installed Portal.

Installation time depends on model downloads, image pulls and native runtime setup.

---

## Open the UI

- **Portal:** http://localhost:3001/pixel
- **Open WebUI, when enabled:** http://localhost:3000
- **Dashboard:** http://localhost:3001
- **OpenCode (IDE, when selected):** http://localhost:3003

Fresh Core installs use Portal. Add `--with-webui` to install Open WebUI too.
Loopback-only Open WebUI opens directly without an account.
A network-bound or ODS proxy install keeps authentication enabled and prompts
the first user to create the admin account.

---

## Architecture

```
macOS Host
  ├── llama-server (native, Metal GPU acceleration)
  ├── Pixel gateway + managed host helpers (native)
  ├── OpenCode web IDE (optional native LaunchAgent)
  └── Docker Desktop
        ├── Open WebUI (port 3000) [optional]
        ├── Dashboard (port 3001)
        ├── LiteLLM API Gateway (port 4000)
        ├── n8n Workflows (port 5678) [optional]
        ├── Qdrant Vector DB (port 6333) [optional]
        ├── SearXNG Search (port 8888) [optional]
        ├── Perplexica Deep Research (port 3004) [optional]
        ├── Pixel edge, ingress, sandbox and workspace preview
        ├── Hermes Agent + auth proxy (optional alternative)
        ├── TEI Embeddings (port 8090) [optional]
        ├── Whisper STT (port 9000) [optional]
        ├── Kokoro TTS (port 8880) [optional]
        └── Privacy Shield (port 8085) [optional]
```

llama-server runs natively for full Metal GPU utilization. Docker containers reach it via `host.docker.internal:8080`.

Portal is enabled by default and disables Hermes while selected. A fresh install
can opt out with `--no-pixel`; this is not a way to disable an existing native
Portal installation. Portal needs neither a separate Lima VM nor access to a
private GitHub repository. Its source and verified install bundle are included
in ODS. See [PIXEL.md](PIXEL.md) for eligibility and authority boundaries.

---

## Managing Your Stack

Run these commands from the installation directory, not the source checkout. The example assumes the default location (`~/ods`).

```bash
cd ~/ods
./ods-macos.sh status          # Health checks for all services
./ods-macos.sh stop            # Stop everything
./ods-macos.sh start           # Start everything
./ods-macos.sh restart         # Restart everything
./ods-macos.sh logs llama-server   # Tail llama-server logs
```

---

## Hardware Tiers

The installer uses the [model catalog](../config/model-library.json) and the
shared selector. For unified-memory hosts it budgets 55% of system RAM for
inference, accounting for model weights, context and runtime overhead. Tier
labels are inputs to selection, not fixed model/context promises.

See the [catalog target table](../../README.md#hardware-and-model-selection)
and [Model Management](MODEL-MANAGEMENT.md). macOS uses native llama.cpp/Metal;
the managed Linux NVIDIA vLLM engine does not apply.

Hermes needs 64K. When selected, the installer checks that floor against fit,
reselects when permitted, or retains the context that fits and reports ODS Talk
unavailable. A background GGUF upgrade restores the selected full-model context.

Override detection only deliberately: `./install.sh --tier 3`.

---

## Troubleshooting

For retained native Pixel activation that stopped at final health or protected
activation, use the maintainer-assisted [initial-install recovery runbook](operations/MACOS-INITIAL-INSTALL-RECOVERY.md).


| Issue | Fix |
|-------|-----|
| "Docker not running" | Start Docker Desktop, wait for whale icon in menu bar |
| "Not Apple Silicon" | Intel Macs are not supported — Apple Silicon (arm64) required |
| "Port in use" | Check for conflicting services: `lsof -i :8080` |
| llama-server crashes | Check memory — your model may be too large for available RAM |
| Docker services slow to start | Inspect image pulls and service logs; optional services change download size |
| Optional embeddings container restarts | Inspect its logs and image architecture; repeated restarts are not proof of readiness |

---

## Files & Locations

| What | Where |
|------|-------|
| Install directory | `~/ods/` |
| Config | `~/ods/.env` |
| Models | `~/ods/data/models/` |
| llama-server binary | `~/ods/llama-server/` |
| OpenCode, when selected | `~/.opencode/bin/opencode` |
| OpenCode config, when selected | `~/.config/opencode/opencode.json` |
| OpenCode LaunchAgent, when selected | `~/Library/LaunchAgents/com.ods.opencode-web.plist` |
| CLI tool | `~/ods/ods-macos.sh` |

---

## Known Limitations

- The bundled ComfyUI GPU overlays target Linux NVIDIA/AMD, not native Metal.
- Unified memory is shared with macOS and Docker; nominal RAM is not all available
  for model weights and context.
- Hardware telemetry depends on available host data. The Dashboard API includes
  an Apple GPU path; missing individual metrics do not mean Metal is unsupported.

---

## Need Help?

- Support matrix: [SUPPORT-MATRIX.md](SUPPORT-MATRIX.md)
- General FAQ: [../FAQ.md](../FAQ.md)
- General troubleshooting: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)

---

*Last reviewed against main: 2026-12-05*
