# Docker Desktop Resources for Windows + WSL2

[Setup index](README.md) · [Documentation index](../README.md)

ODS's recommended Windows install uses Docker Desktop's WSL2 backend and a
qualified Ubuntu distribution. Resource changes should follow measured limits
from the selected workload. There is no universal memory percentage, GPU power
limit, restart schedule or tokens-per-second target established by this repo.

## Required integration

Enable Docker Desktop's WSL2 engine and integration for the distribution chosen
by `install.ps1`. Check `docker info` and `docker compose version` from inside
that distribution. The bootstrap reports missing integration before installing
the Linux stack. See [Windows Quickstart](../WINDOWS-QUICKSTART.md).

For NVIDIA, Windows supplies the driver and Docker Desktop supplies container
GPU integration. Do not install another Container Toolkit in Ubuntu for this
path. AMD inference runs on Windows, so increasing a Linux container's GPU
allocation does not change that native engine. See
[GPU placement](../WINDOWS-QUICKSTART.md#gpu-placement).

## Memory and model placement

Budget for Windows, WSL/Docker, the selected model, context/KV cache and optional
services. WSL RAM is not NVIDIA VRAM. On AMD unified-memory hosts, the Windows
model runtime shares system memory with other processes.

Inspect actual use before changing resource limits:

```powershell
docker stats --no-stream
wsl -d Ubuntu -- free -h
```

Use the selected distro name. Model and context changes belong in Models and
must pass activation/readback. [Hardware guidance](HARDWARE-GUIDE.md) and
[model management](../MODEL-MANAGEMENT.md) explain catalog fit limits. Container
llama.cpp has explicit opt-in [performance settings](../operations/container-performance-tuning.md);
those are not native Windows runtime settings.

## Disk and configuration

Keep enough space for images, model weights, verified downloads and update
staging. The Ubuntu runtime, Docker's storage and the managed Windows AMD model
store are distinct locations. Use the platform's supported storage controls and
preserve installation paths/ownership when planning a move.

Do not delete Docker data, prune unrelated images/volumes, disable antivirus or
change network mode as a routine performance fix. These operations are not
required by ODS's install contract. Port conflicts should be solved through the
service's documented override; dashboard 3001 is already occupied and is not a
spare Open WebUI port.

## Measure before and after

Record the source, engine/model identity, context, concurrency and enabled
services. Compare startup, real chat/tool behavior and memory use under the same
workload. Driver visibility and a healthy container are separate from model
quality and application readiness. Historical performance estimates are not
release guarantees.

For failures, use [Windows troubleshooting](../WINDOWS-TROUBLESHOOTING-GUIDE.md)
and [support bundles](../operations/SUPPORT-BUNDLE.md). A WSL shutdown or Docker restart
interrupts active work; coordinate it before applying resource changes.
