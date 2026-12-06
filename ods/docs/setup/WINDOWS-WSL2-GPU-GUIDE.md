# Windows WSL2 GPU Guide for ODS

[Setup index](README.md) · [Documentation index](../README.md)

The top-level `install.ps1` installs ODS and Portal inside Ubuntu/WSL2.
**NVIDIA** inference uses Docker Desktop GPU passthrough. **AMD** inference uses
an installation-owned Windows `llama-server.exe` Vulkan process; it does not
require ROCm inside WSL. See [Windows Quickstart](../WINDOWS-QUICKSTART.md).

## Prerequisites

The bootstrap requires WSL2, a qualified Ubuntu release with systemd and a
non-root user, plus Docker Desktop integration for that distro. For NVIDIA it
checks driver **570 or newer**, visibility through WSL's `nvidia-smi`, and
Docker's NVIDIA runtime before the Linux installer changes the installation.

Install the NVIDIA driver on Windows. Do not install a Linux NVIDIA driver,
CUDA toolkit or a second Container Toolkit inside Ubuntu for Docker Desktop.
Model fit is determined separately; a fixed VRAM threshold does not guarantee
a particular catalog model or context.

## Installation Steps

Follow the [PowerShell quickstart](../WINDOWS-QUICKSTART.md#start-in-windows-powershell).
Its top-level bootstrap handles prerequisites and restart continuation. Use a
normal non-elevated Windows session and allow elevation only when requested for
prerequisites. An existing qualified distro is reused according to the
quickstart's selection rules.

## Quick Verification

Run in PowerShell, substituting the selected distro for `Ubuntu`:

```powershell
# Windows driver
nvidia-smi --query-gpu=driver_version --format=csv,noheader
# GPU visible inside the selected WSL distro
wsl -d Ubuntu -- /usr/lib/wsl/lib/nvidia-smi -L
# Docker Desktop integration and runtime registration
wsl -d Ubuntu -- docker info --format '{{json .Runtimes}}'
wsl -d Ubuntu -- docker compose version
```

These are NVIDIA visibility checks, not model readiness tests. Finish inside the
installed Ubuntu environment with `ods status`, `ods doctor`, Models readback and
a real Portal message. Container llama.cpp logs are available through
`ods logs llama-server`; gateway logs through `ods logs litellm`.

## AMD placement and ownership

The Windows bootstrap prepares the pinned Vulkan runtime, verifies its files
and device, and ties its scheduled task/model store to one Windows owner, WSL
distro and ODS installation. It verifies inference before handing the route to
Ubuntu. A new install without a usable Vulkan device or fitting model can retain
the CPU route. Native endpoints are authenticated; the default port is 8080 with
18080/28080 fallback, or the explicit `AMD_INFERENCE_PORT` selection.

Models can control that process only after ownership verification. A separately
managed server stays external. Reruns can migrate the earlier Lemonade-managed
path to llama.cpp; see the [migration guide](../operations/MIGRATION-LEMONADE-TO-LLAMACPP.md).
Do not diagnose AMD with NVIDIA commands or assume Docker GPU visibility is
required for its Windows process.

## Common Issues

| Failure | Next step |
|---|---|
| Driver older than 570 | Update the Windows driver and recheck the selected distro |
| GPU visible in Windows only | Check WSL2 and the distro's WSL-provided driver view |
| GPU visible in Ubuntu but Docker runtime absent | Enable Docker Desktop WSL2 integration for that distro |
| Out of memory | Inspect actual model/context and competing memory use; choose through Models |
| Portal route unavailable | Check gateway, native/container engine and pending model transaction separately |
| Interrupted setup | Follow its reported continuation/recovery action; preserve private state and model files |

There is no ODS requirement for `gpu=true` in `.wslconfig`. Do not delete
Docker data or unregister Ubuntu as a GPU repair. See the broader
[Windows troubleshooting guide](../WINDOWS-TROUBLESHOOTING-GUIDE.md). A WSL shutdown
interrupts every distribution; finish active work before restarting it.

## Performance Tuning

Use [Docker resource guidance](DOCKER-DESKTOP-OPTIMIZATION.md) and measured
model/runtime evidence. This repo does not establish one optimal `.wslconfig`,
resource percentage or Windows-versus-Linux speed ratio. Changing WSL memory
limits does not add NVIDIA VRAM or directly tune Windows-native inference.

## Verification Checklist

- Driver and selected distro agree on the NVIDIA device, where applicable.
- Docker Desktop answers from that distro with Compose v2.
- Models shows the actual selected engine/model/context, not just saved settings.
- Portal completes a real message and required tool journey.
- Qualification records name the source revision, hardware and any skipped work.

For release claims, use [VALIDATION-MATRIX.md](../releases/VALIDATION-MATRIX.md).
