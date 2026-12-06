# Intel Arc GPU Guide

*Source reviewed: 2026-12-06*

Intel Arc is an **experimental Linux SYCL path**. The checkout includes detection,
tier mappings and Compose overlays, but does not establish an accepted Arc
installation or measured throughput. The [Support Matrix](SUPPORT-MATRIX.md) and
[Validation Matrix](releases/VALIDATION-MATRIX.md) define that boundary.

The default source-build path also has an installer gap: phase 08 skips the local
SYCL image, and phase 11 does not include `llama-server` in its explicit build
list before launching with `--no-build --pull never`. Do not assume a fresh Arc
install will prepare its inference image automatically.

## Hardware and model selection

The [Linux detector](../installers/lib/detection.sh) checks an Intel Arc VGA name
from `lspci` and a limited set of Intel PCI device IDs in sysfs. This covers an
A-series detection path; it does not establish recognition of every Arc card or
B-series support. It reads VRAM from `lmem_total_bytes`, so review the reported
memory before accepting a tier.

The [tier map](../installers/lib/tier-map.sh) defines these fallback values:

| Installer tier | Intended memory class | Qwen profile fallback | Gemma 4 profile fallback | Fallback context |
|---|---|---|---|---:|
| `ARC` | 12 GB+; A770 is the source example | Qwen3.5 9B Q4_K_M | Gemma 4 E4B Q4_K_M | 32,768 |
| `ARC_LITE` | Below 12 GB; A750/A380 are the source examples | Qwen3.5 4B Q4_K_M | Gemma 4 E2B Q4_K_M | 16,384 |

These are installer identifiers, not qualification ratings or model-fit promises.
The [catalog selector](../scripts/select-model.py) normally refines the choice
from [model metadata](../config/model-library.json), the requested profile and
available memory. The resulting model and context can differ from this table.
A catalog choice alone does not qualify the pinned SYCL binary for that model.
No verified A310 fit, concurrent-user capacity or Arc performance benchmark is
recorded here.

## Host Driver Setup

Use drivers and packages appropriate to the actual Linux distribution, kernel
and GPU. The checkout does not provide a validated driver-install recipe for
every Ubuntu/Debian release. Both overlays require host GPU access through
`/dev/dri`; their source notes identify Level Zero and OpenCL runtimes.

Before trying the experimental overlay, inspect the host:

```bash
lspci | grep -i 'VGA\|Display\|3D'
ls -l /dev/dri
getent group video
getent group render
clinfo
ze_info
```

The last two commands require their corresponding diagnostic tools. A library
being installed does not prove that the runtime can enumerate or use the GPU.
Host group membership and the numeric `VIDEO_GID`/`RENDER_GID` passed to the
container must permit access to its render device.

## Installation

From the checkout's `ods/` directory, the installer accepts explicit tier
selection when detection is unsuitable:

```bash
./install.sh --tier ARC
./install.sh --tier ARC_LITE
```

Use only the tier appropriate to the reported hardware. These commands select an
experimental path; they do not close the image-build or hardware-acceptance gaps.
Read [Installer Trust](INSTALLER_TRUST.md) before choosing an install source.

### What the installer does for Intel Arc

- [Phase 02](../installers/phases/02-detection.sh) runs detection, includes
  additional checks when the detector reports the Intel backend, resolves the
  tier and refines model selection through the catalog.
- [Compose selection](../installers/lib/compose-select.sh) prefers
  `docker-compose.arc.yml` for the Arc tier/backend when no capability-profile
  overlay set takes precedence.
- [Phase 06](../installers/phases/06-directories.sh) writes the selected model,
  context, backend, GPU group IDs and oneAPI settings to `.env`. It preserves an
  existing `ONEAPI_DEVICE_SELECTOR` override.
- [Phase 08](../installers/phases/08-images.sh) skips pre-pulling the local SYCL
  image. [Phase 11](../installers/phases/11-services.sh) launches services with
  builds disabled; its explicit local-image list currently omits `llama-server`.

## Docker Compose Overlay

Both files are in `ods/`:

| Overlay | Inference image | Override |
|---|---|---|
| [`docker-compose.arc.yml`](../docker-compose.arc.yml) | Local build from `intel/oneapi-basekit`; default llama.cpp source tag `b9014` with a checked commit | `LLAMA_ARC_IMAGE`; build inputs `LLAMA_TAG`, `LLAMA_COMMIT`, `ONEAPI_VERSION` |
| [`docker-compose.intel.yml`](../docker-compose.intel.yml) | Digest-pinned `server-intel-b9014` image | `LLAMA_SERVER_IMAGE` |

The second overlay is available for manual use and as the resolver's fallback
when the Arc overlay is absent. Setting an image variable does not change which
overlay the installer selects. A replacement image and model need their own
compatibility check; retain exact source and digest identities.

### Manual build inspection

With the intended `.env` and model paths prepared, these commands resolve the
minimal inference overlay and explicitly build its local image:

```bash
docker compose -f docker-compose.base.yml -f docker-compose.arc.yml config
docker compose -f docker-compose.base.yml -f docker-compose.arc.yml build llama-server
```

This is image preparation, not an installed application acceptance check. Use the
complete resolved service stack for installation and operation; extension layers
are separate from the minimal example above.

### Key `.env` variables for Arc

| Variable | Source behavior |
|---|---|
| `GPU_BACKEND` | Arc tier mapping sets `sycl` |
| `N_GPU_LAYERS` | Tier and overlay default to `99`; actual offload needs runtime verification |
| `VIDEO_GID`, `RENDER_GID` | Installer reads host group IDs; verify them against the render device |
| `ONEAPI_DEVICE_SELECTOR` | Defaults to `level_zero:gpu`; overlay notes recommend `level_zero:0` when isolating one Intel GPU |
| `CTX_SIZE` | Installer writes the selected context; overlay fallback is `32768` |
| `LLAMA_BATCH_SIZE`, `LLAMA_THREADS`, `LLAMA_PARALLEL` | Overlay defaults are `2048`, `4`, `1` |

Both overlays set `ZES_ENABLE_SYSMAN=1` directly. They deliberately omit
`SYCL_CACHE_PERSISTENT` and record a persistent-cache failure in the pinned
runtime; do not present cache tuning as a validated speedup.

## Known Limitations

- Arc runtime and model compatibility still require target-hardware validation.
  The local image uses oneAPI `2025.0.0-0-devel-ubuntu22.04` and llama.cpp `b9014`
  by default; no successful build or installed journey is established by this guide.
- There is no Arc-specific ComfyUI or Whisper GPU overlay in this checkout.
- Multi-GPU behavior, flash attention, image size, build time and throughput are
  not qualified here. The removed performance tables had no linked measurement
  receipt and must not be used for sizing or hardware purchases.
- This Linux container path does not establish Intel GPU passthrough under
  Windows/WSL2. Follow [Windows Quickstart](WINDOWS-QUICKSTART.md) and its supported
  runtime paths rather than treating Linux `/dev/dri` instructions as Windows acceptance.

## Troubleshooting

For device enumeration or permission errors, compare the host render nodes,
Level Zero diagnostics, container device mappings and group IDs. Use the full
resolved Compose stack when inspecting logs or recreating services. A
`ZE_RESULT_ERROR_DEVICE_LOST` message alone does not identify the cause.

For multiple Intel GPUs, check which device the selector exposes before changing
`ONEAPI_DEVICE_SELECTOR`. After changing environment settings, recreate the
service; a container restart alone does not apply a changed environment.

For a missing local image, inspect the build gap described above before retrying
the installer. For model-load failure, check the exact GGUF architecture and
pinned SYCL binary before changing context or claiming CPU fallback.

## Related Docs

- [Support Matrix](SUPPORT-MATRIX.md) — platform status and validation limits
- [Hardware Guide](setup/HARDWARE-GUIDE.md) — memory classes and model fit
- [Troubleshooting](TROUBLESHOOTING.md) — general installer diagnostics
- [llama-server](../extensions/services/llama-server/README.md) — runtime tuning and evidence
- [SYCL Dockerfile](../images/llama-sycl/Dockerfile) — exact source-build contract
