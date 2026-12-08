# ODS Hardware Sizing

[Setup index](README.md) · [Documentation index](../README.md)

> **Superseded content.** The February 2026 buying guide that used to live here
> (prices, recommended builds and per-tier user counts) no longer matched the
> model catalog and had no published measurements behind it, so it was
> retired. Its history remains in Git. This page now summarizes what the
> installer actually does with your hardware.

## How ODS sizes a machine

The installer measures GPU memory (or unified memory, or system RAM on a
CPU-only machine), assigns a hardware tier, and then picks the best installable
model and context size from its catalog for that memory. The
[hardware table in the README](../../../README.md#hardware-auto-detection) lists
catalog context targets, not fixed hardware-to-model assignments. After installing, Dashboard → Models
shows every catalog model with a memory estimate, so you can choose another one.

GGUF selection considers architecture, runtime, memory class, model priorities
and context-aware fit. Unified-memory selection budgets 55% of system RAM;
CPU selection uses a bounded RAM budget. The selected context can be below the
catalog target. Hermes needs 64K and is unavailable if that floor cannot fit.

Fresh native Linux NVIDIA installs also evaluate [catalog vLLM models](VLLM-SETUP.md)
for one eligible GPU. Neither aggregate VRAM nor a tier label guarantees a
particular model, context, throughput or enabled-app capability.

## Disk and memory

The Linux preflight has the following tier baselines for disk and RAM. It also
checks space for the selected model plus 15 GB; model snapshots, optional
services and caches can require more:

| Hardware (GPU memory) | Free disk | Recommended RAM |
|-----------------------|-----------|-----------------|
| NVIDIA GPU under 4 GB (tier 0) | 15 GB | 4 GB |
| CPU only, or GPU 4-11 GB (tier 1) | 30 GB | 16 GB |
| 12-19 GB (tier 2) | 50 GB | 32 GB |
| 20-39 GB (tier 3) | 80 GB | 48 GB |
| 40-89 GB (tier 4) | 150 GB | 64 GB |
| AMD Strix Halo, under 90 GB / 90 GB or more | 80 / 120 GB | 64 / 96 GB |

Use an SSD: model loading time is dominated by disk read speed.

## Drivers

- **NVIDIA:** driver 570 or newer (575 or newer for GPU-accelerated Whisper).
  Blackwell GPUs need the open kernel modules. On WSL2, install the driver in
  Windows, never inside Ubuntu.
- **AMD Strix Halo:** see the [support matrix](../SUPPORT-MATRIX.md) for the
  validated configuration.

## Platform status

The [support matrix](../SUPPORT-MATRIX.md) describes supported paths and hardware
limits. Candidate-specific validation is recorded separately in the
[validation matrix](../releases/VALIDATION-MATRIX.md). In short: Linux with NVIDIA or AMD Strix Halo, macOS on Apple
Silicon, and Windows through Ubuntu on WSL2 are supported. AMD discrete GPUs
are detected but not yet validated. Intel Arc has limited Linux A-series
detection and an explicit `--tier` override; its local image preparation and
runtime acceptance remain experimental ([Intel Arc guide](../INTEL-ARC-GUIDE.md)).

## Throughput and users

A hardware tier does not guarantee throughput or a concurrent-user count. The llama.cpp
default is one parallel slot (`LLAMA_PARALLEL=1`); this does not describe vLLM
concurrency. To serve several
people, see [Multi-User Setup](../MULTI-USER-SETUP.md) and benchmark on your own
hardware (`ods benchmark`).
