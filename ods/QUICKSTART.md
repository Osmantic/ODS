# ODS Quick Start

> **Release channel:** the install commands on this page fetch development `main`, which is not signed. A signed-source path is staged in [Verified Install Preview](docs/VERIFIED_INSTALL_PREVIEW.md); it is not active until the first eligible immutable release is published, and historical `v3.0.0` is not eligible.

One command to a running local AI stack. The installer detects your hardware,
chooses a model, writes the config, starts the services, and leaves you with a
chat UI plus the `ods` management command.

This quickstart covers Linux, macOS, and Windows. For deeper platform notes,
see [MACOS-QUICKSTART.md](docs/MACOS-QUICKSTART.md),
[WINDOWS-QUICKSTART.md](docs/WINDOWS-QUICKSTART.md), and
[SUPPORT-MATRIX.md](docs/SUPPORT-MATRIX.md).

## Prerequisites

**Linux:**

- Docker with Compose v2+
- `curl` and `git`
- NVIDIA Container Toolkit for NVIDIA GPUs, the AMD GPU render node
  (`/dev/dri`; also `/dev/kfd` for the optional ROCm image) for AMD, or Intel
  compute runtime for Arc
- Free disk for the selected model and services; see [Hardware Sizing](docs/setup/HARDWARE-GUIDE.md)

**macOS:**

- Apple Silicon Mac
- Docker Desktop running
- 16 GB+ unified memory recommended
- Free disk for the selected model and Docker images; large models need substantially more than 20 GB

**Windows:**

- Windows 10/11
- Docker Desktop with WSL2 backend enabled and running
- NVIDIA GPU or AMD Strix Halo recommended
- A normal user PowerShell session. Do not run the installer as Administrator
  unless you deliberately want admin-owned files under your user profile.

## Install

### Linux/macOS One-Liner

```bash
curl -fsSL https://install.osmantic.com/ods.sh | bash
```

The hosted endpoint proxies the current bootstrap from repository `main`.
Reviewed merges reach it automatically after edge-cache refresh. `ODS_REF` selects a compatible repository checkout. See
[Installer Trust](docs/INSTALLER_TRUST.md) to inspect the script or install an
audited commit manually; no release has qualified for the verified channel yet.

Do not run this command from Windows PowerShell; use the Windows installer below.

### Manual Clone

```bash
git clone https://github.com/Osmantic/ODS.git ~/src/ODS
cd ~/src/ODS
./install.sh
```

On macOS, keep the clone out of `~/ODS`: the disk is case-insensitive, so that
is the same folder as the default install directory `~/ods`.

### Windows

Use the [Windows Quickstart](docs/WINDOWS-QUICKSTART.md#start-in-windows-powershell)
for the maintained PowerShell command and prerequisite checks.

The Windows command guides Ubuntu/WSL2 preparation and requires Pixel. Fresh installs disable Hermes; reruns preserve a previously added Hermes selection. It installs missing WSL, Docker Desktop and Ubuntu after asking, continues by itself after the one restart, and opens Portal when done. See [Windows Quickstart](docs/WINDOWS-QUICKSTART.md).

Useful install flags:

| Linux/macOS | Windows | Purpose |
|-------------|---------|---------|
| `--all` | `-All` | Enable the recommended full stack |
| `--voice` | `-Voice` | Enable Whisper STT and Kokoro TTS |
| `--workflows` | `-Workflows` | Enable n8n workflows |
| `--rag` | `-Rag` | Enable Qdrant and embeddings |
| `--pixel` | — | Require Pixel on an eligible host (native on macOS) |
| `--no-pixel` | — | Opt out of Pixel on a fresh install; not a native macOS removal command |
| `--no-hermes` | `-NoHermes` | Disable the Hermes fallback agent |
| `--no-bootstrap` | `-NoBootstrap` | Wait for the full model instead of fast-start |
| `--tier 3` | `-Tier 3` | Force a hardware/model tier |

## Uninstall

Linux/macOS, or inside Ubuntu for Windows/WSL:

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

Use `--keep-data` or `--keep-models` to preserve local state. `--keep-data`
keeps `data/`, `.backups/`, `presets/`, owned Docker volumes and update snapshots
in `~/.ods` on the shell uninstall path. It still deletes `.env` (your settings
and generated secrets) and `config/`. If you plan to reinstall over the kept data,
copy those somewhere safe first and put `.env` back before running the
installer; without it, the installer generates new secrets.

If the Windows
runtime folder is partial and `.\ods.ps1` is missing, run
`.\ods\installers\windows\ods.ps1 uninstall --force` from a source checkout.

## What Happens First

Eligible llama.cpp installs start Qwen3.5 2B while a larger target downloads,
then restart the model server on the verified full model. In-flight requests
need a retry. Bootstrap is skipped for an already available target, offline or
cloud mode, vLLM, and the host-native Windows model route.

Pixel is the default on qualified Ubuntu 24.04/26.04 or Debian 12 with systemd,
and on Apple Silicon through the native installer. The Windows entry point
requires the qualified WSL2 path. Other supported Linux hosts can use Hermes;
see [Pixel eligibility](docs/PIXEL.md).

The bootstrap context target is 64K. The full model keeps its selected context,
not a universal 128K. If the Hermes 64K floor cannot fit, the installer retains
a safe context and reports ODS Talk unavailable.

Check progress on Linux/macOS, or in the Ubuntu shell on Windows:

```bash
ods status
tail -f ~/ods/logs/model-upgrade.log
```

The upgrade log applies only when a background model download was started.

## Open The UI

- **Portal**, on eligible installs: http://localhost:3001/pixel
- **Dashboard:** http://localhost:3001
- **Open WebUI**, when enabled: http://localhost:3000
- **OpenCode IDE**, when enabled: http://localhost:3003

Fresh eligible Core installs use Portal. On Linux/macOS, add `--with-webui`
if you also want Open WebUI. Loopback-only Open WebUI can open without an account. Network-bound
or proxy installations retain its authentication and first-admin setup.

## Validate The Install

```bash
ods status
ods chat "Say exactly: ODS is ready."
ods doctor
```

On Windows, run the same `ods` commands inside the Ubuntu distribution used
by the installer. `ods.ps1` belongs to the legacy native Windows installation.

For a lower-level source-tree check on Linux/macOS, or inside Ubuntu for Windows/WSL:

```bash
cd ~/ods
./ods-preflight.sh
./scripts/ods-test.sh
```

## Test The Local API

Test a real completion with `ods chat` or Portal through the configured route.
The authenticated OpenAI-compatible gateway is `http://localhost:4000/v1` and
uses `LITELLM_KEY` from the installed `.env`.

Direct engine endpoints differ: Linux container llama-server normally publishes
`11434`, native macOS uses `8080`, and Windows AMD uses an authenticated native
endpoint selected during installation. Managed vLLM has no host port. See the
[endpoint table](../README.md#after-installation) and platform quickstarts;
do not assume `11434` reaches every backend.

## Hardware Tiers

The installer auto-detects your GPU, memory, and platform, then picks an
appropriate model and context window. The catalog targets and support classifications are documented in:

- [README.md](README.md#hardware-tiers)
- [HARDWARE-GUIDE.md](docs/setup/HARDWARE-GUIDE.md)
- [SUPPORT-MATRIX.md](docs/SUPPORT-MATRIX.md)

Override detection only when you know the target tier:

```bash
./install.sh --tier 3
```

```powershell
.\install.ps1 -Tier 3
```

## Common Issues

### Out Of Memory

Use Dashboard → Models to inspect fit and select a smaller GGUF model or context.
Hermes needs `65536` tokens; if that cannot fit, ODS Talk is unavailable. For
vLLM, follow the [managed engine guide](docs/setup/VLLM-SETUP.md).

### WebUI Shows No Models

The inference engine may still be loading or the full model may still be
downloading. Check:

```bash
ods status
ods logs llm
```

### Port Conflicts

Edit `.env` and restart:

```bash
WEBUI_PORT=9090
OLLAMA_PORT=11435
```

`OLLAMA_PORT` controls the Linux container llama-server host port; it does not
move native inference or publish vLLM. Keep port `3001` for the Dashboard.

### Docker Desktop Not Running

Start Docker Desktop, wait until it reports ready, then rerun the installer.

## Manage The Stack

Linux/macOS, or inside the Ubuntu shell on Windows:

```bash
ods status
ods start
ods stop
ods restart
ods logs llm
ods update
```

For an existing native macOS Portal installation, use the managed update path
in [Pixel](docs/PIXEL.md); the base installer protects installed native state.

## Next Steps

- Open the Dashboard at http://localhost:3001 to watch service health.
- Open Portal on eligible hosts, or select Hermes for supported agent workflows.
- Enable n8n workflows when you want automations.
- Enable RAG when you want local document/vector search.
- Read [MODEL-MANAGEMENT.md](docs/MODEL-MANAGEMENT.md) before swapping GGUFs.
