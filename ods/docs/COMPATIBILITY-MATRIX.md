# ODS Compatibility Matrix

This is the installation compatibility summary. The
[Support Matrix](SUPPORT-MATRIX.md) owns platform status, and the
[Validation Matrix](releases/VALIDATION-MATRIX.md) identifies the evidence required for a
release candidate. A detected GPU or passing distro-container check does not
qualify every driver, model or installation on that platform.

## Platform overview

| Platform | Entry point | Runtime and limits |
|---|---|---|
| Linux NVIDIA | `./install.sh` | Supported CUDA path; eligible native Linux/local catalog models can use [vLLM](setup/VLLM-SETUP.md) |
| Linux AMD Strix Halo | `./install.sh` | Supported llama.cpp Vulkan path; ROCm is a separate selection |
| Linux AMD discrete | `./install.sh` | Detected/routed, but hardware/model validation is still required |
| Linux Intel Arc | Limited Linux A-series detection; explicit `--tier ARC` or `--tier ARC_LITE` when needed | Experimental SYCL path; local image preparation and target-hardware qualification remain required |
| Linux CPU | `./install.sh` | Catalog fit limits apply; no promise of interactive performance |
| Apple Silicon macOS | `./install.sh` | Supported native Metal inference, native Pixel and host helpers, plus Docker services |
| Intel macOS | — | Unsupported by the current macOS installer |
| Windows | `install.ps1` from PowerShell | Supported Ubuntu/WSL2 + Docker Desktop path; NVIDIA through WSL2, AMD through a managed Windows Vulkan process |

Use the [Windows quickstart](WINDOWS-QUICKSTART.md) for the recommended PowerShell
entry point. The legacy native PowerShell installer is not that entry point;
its existence does not establish a supported installation without WSL2/Docker.

## Linux: distros and package managers

The installer detects the distro through `/etc/os-release`. The current
[CI smoke matrix](../../.github/workflows/matrix-smoke.yml) covers 11 distro
containers:

| Family | Package manager | CI coverage |
|---|---|---|
| Debian/Ubuntu | apt | Ubuntu 22.04, 24.04, 26.04; Debian 12; Mint 21.3 |
| Fedora/RHEL | dnf | Fedora 41; Rocky Linux 9 |
| Arch | pacman | Arch; Manjaro; CachyOS |
| openSUSE | zypper | Tumbleweed |

These checks cover package-manager detection, prerequisite installation and
installer syntax, not full installations or GPU execution. Use
[Linux portability](setup/LINUX-PORTABILITY.md) for distro-specific prerequisites.
Portal's Linux/WSL2 host runtime has narrower eligibility: Ubuntu 24.04/26.04 or
Debian 12 with systemd as PID 1. Other supported paths retain the documented
agent fallback. See [Portal eligibility](PIXEL.md#linux-and-wsl2-eligibility).

## RAM, disk and model selection

There is no universal minimum that guarantees a useful model or every optional
service. The [model catalog](../config/model-library.json),
[selector](../scripts/select-model.py) and
[requirements phase](../installers/phases/04-requirements.sh) determine fit and
installation checks. Weights, context/KV cache, runtime overhead, container
images and selected services all consume resources.

On unified-memory hosts, system RAM is shared with inference. Do not treat the
host's full advertised RAM as dedicated VRAM. Consult the
[hardware guide](setup/HARDWARE-GUIDE.md) and [model management](MODEL-MANAGEMENT.md)
for current selection and context behavior. An older PC's age alone establishes
neither compatibility nor performance.

## Docker and platform prerequisites

Linux requires Docker and Compose v2; the installer can prepare supported
Linux dependencies. macOS requires Apple Silicon and a running supported Docker
provider. Windows requires WSL2, Ubuntu and Docker Desktop's WSL2 integration;
follow the Windows bootstrap and any requested restart.

The Linux NVIDIA container path also requires compatible host drivers and the
NVIDIA Container Toolkit. Native AMD inference on Windows is not AMD GPU
passthrough into Linux containers. Platform instructions are in
[macOS quickstart](MACOS-QUICKSTART.md),
[Windows quickstart](WINDOWS-QUICKSTART.md) and
[Support Matrix](SUPPORT-MATRIX.md).

## Extensions and version compatibility

The bundled registry and optional library have different roles. A library recipe
is not a promise that its application is installed, enabled or qualified on every
backend. Manifests declare dependencies, platform/backend support and ODS version
bounds; configuration validation checks the declared contract, not real hardware
behavior.

Use [EXTENSIONS.md](development/EXTENSIONS.md), the
[bundled catalog](../extensions/CATALOG.md), the
[library](../extensions/library/README.md) and the
[manifest schema](../extensions/schema/README.md). Check the selected entry's
manifest instead of assuming every extension has the same minimum ODS version.
