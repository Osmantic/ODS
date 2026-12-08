# December 2026 documentation review

[History index](README.md) · [Documentation index](../../README.md)

Reviewed 2026-12-05 against local `main` at `cc2dd82f7`. The root README already
had unstaged edits when this review began; those were preserved and revised.
This record describes documentation work, not a new runtime validation or release.

[Documentation index](../../README.md) · [Project README](../../../../README.md) · [Operator overview](../../../README.md)

## Corrections

| Surface | Correction | Source of truth |
|---|---|---|
| Positioning and install | One ODS implementation; current shell and Windows entry points; unsigned-main warning | [Manifest](../../../manifest.json), [Quick Start](../../../QUICKSTART.md), [Installer Trust](../../INSTALLER_TRUST.md) |
| Windows operations | Manage the recommended runtime inside Ubuntu/WSL2; label native `ods.ps1` instructions as legacy | [Windows entry point](../../../installers/windows-portal.ps1), [Windows Quickstart](../../WINDOWS-QUICKSTART.md) |
| macOS | Native Metal and Pixel with Docker supporting services; optional WebUI; memory-aware model/context selection | [macOS installer](../../../installers/macos/install-macos.sh), [macOS compose](../../../installers/macos/docker-compose.macos.yml), [macOS Quickstart](../../MACOS-QUICKSTART.md) |
| Engine choice | Managed catalog vLLM on eligible native Linux NVIDIA; local-only routing and no host inference port | [Engine rules](../../../installers/lib/llm-backend.sh), [vLLM overlay](../../../docker-compose.vllm.yml), [vLLM guide](../../setup/VLLM-SETUP.md) |
| Model behavior | Catalog targets are not guaranteed hardware assignments; fit constrains context and agent availability | [Catalog](../../../config/model-library.json), [selector](../../../scripts/select-model.py), [model selection](../../../extensions/services/dashboard-api/model_selection.py), [model memory](../../../extensions/services/dashboard-api/model_memory.py), [Model Management](../../MODEL-MANAGEMENT.md) |
| Services and extensibility | 31 bundled manifests, 170 library entries; Core differs from the complete registry; enablement and startup are separate | [Bundled services](../../../extensions/services/), [library](../../../extensions/library/services/), [registry](../../../lib/service-registry.sh), [CLI](../../../ods-cli), [Extensions](../../development/EXTENSIONS.md) |
| Installer architecture | 14 ordered phase files, including external-service discovery; remove stale library counts | [Libraries](../../../installers/lib/), [phases](../../../installers/phases/), [architecture](../../architecture/INSTALLER-ARCHITECTURE.md) |
| Endpoints and operations | Portal versus optional WebUI, native versus container inference, valid port overrides and commands | [Base compose](../../../docker-compose.base.yml), [environment example](../../../.env.example), [provider modes](../../architecture/ENGINE-PROVIDER-MODES.md), [mode switching](../../MODE-SWITCH.md), [post-install checks](../../setup/POST-INSTALL-CHECKLIST.md) |
| Uninstall | Shell `--keep-data` preserves data, backups, presets and update snapshots; `.env` and `config/` still need separate preservation | [Uninstaller](../../../ods-uninstall.sh), [installation FAQ](../../../FAQ.md) |
| Privacy and licensing | Local processing and loopback defaults; explicit external-service boundaries; Pixel and model terms retained | [Project privacy section](../../../../README.md#privacy-and-security), [Licensing](../../../LICENSING.md), [Pixel](../../PIXEL.md) |

The [hardware FAQ](../../FAQ.md), [Hardware Sizing](../../setup/HARDWARE-GUIDE.md) and
[friendly guide](../../architecture/HOW-ODS-SERVER-WORKS.md) now use these same boundaries.
Unsubstantiated timings, hardware/model promises, old vLLM benchmarks, universal
privacy claims and future vLLM integration prose were removed.

<a id="why-nvidia-remains-tier-b"></a>

## Support labels resolved

The first pass preserved the inherited letter grades while documenting the
missing promotion criteria. The follow-up review removes those grades from
current support guidance: neither the matrix nor the standing fleet evidence
establishes a useful NVIDIA-versus-Strix-Halo support ranking.

[Support Matrix](../../SUPPORT-MATRIX.md) now uses Supported, Experimental and
Validation required, with hardware and runtime limits. Both Linux NVIDIA and
Strix Halo remain supported. [Platform Truth Table](../../PLATFORM-TRUTH-TABLE.md)
separately states the evidence required for candidate claims. The model-sizing
tiers used by the installer are unchanged; no runtime support was promoted.

The eleven distro CI lanes check package-manager detection, prerequisites and
syntax; they are not eleven full GPU installs. Evidence comes from
[matrix-smoke.yml](../../../../.github/workflows/matrix-smoke.yml) and the
[Validation Matrix](../../releases/VALIDATION-MATRIX.md).

## Why the historical release badge stays absent

The `release-v3.0.0` badge was already absent from the working README captured
before editing. Restoring it would conflict with the documented install-source
warning: local `v3.0.0` is a lightweight tag at
`bec0c42e7c9885a5aecd419a166a6a81e0d37236`, predating dashboard API security fix `84f4a8a10`.
The release-channel docs identify it as affected by
[GHSA-vqpg-pvjj-4cmq](https://github.com/Osmantic/ODS/security/advisories/GHSA-vqpg-pvjj-4cmq).

[Release Channels](../../RELEASE_CHANNELS.md) and
[V3 release notes](RELEASE_NOTES_3.0.0.md) record an immutable historical release,
but no qualifying signed source bundle or signed annotated tag. Installer Trust
previously also claimed the immutable flag was missing; that contradiction is
corrected. Immutability alone does not satisfy the
[signed-source contract](../../releases/SIGNED_SOURCE_RELEASES.md).

The README now labels `3.0.0` as the manifest source version alongside the
development install source. Neither badge advertises an eligible signed release.
The verified installer remains a separate, unqualified channel in this checkout.
A manifest version or removal of a prerelease label is not release qualification.
See [Release Validation](../../releases/RELEASE_VALIDATION.md) and
[Installer Trust](../../INSTALLER_TRUST.md).

## History used to find documentation drift

| Commits | Behavior checked |
|---|---|
| `9ed172f86`, `68c1c9c5b`, `666056e45`, `07e551621` | Managed vLLM compose, verified catalog downloads, automatic selection and RTX PRO allocation |
| `2fda014de`, `f91f7c00d`, `5284d5470` | Native activation proof, owned-engine bootstrap and real local-route verification |
| `a3fb9d477`, `379c77008`, `1ebc35008`, `9055e4e95` | macOS startup, retained native settings and lean Windows gateways |
| `58b547240`, `148a517c9` | Context/slot settings and container allocation diagnostics |
| `e0272eb53`, `cc2dd82f7` | V3/main presentation and CI filter changes; no new signed-release evidence |

Historical release receipts, remediation records, planned implementation notes
and vendored documentation were not rewritten as current validation results.

The later [end-to-end history review](../reviews/2026-12-05-history/README.md)
expands this pass to the complete document inventory and records additional
architecture, Windows, integration and security-guide corrections.

## Verification and remaining limits

Documentation checks cover relative file links and anchors in edited files,
incoming links to changed documents, forbidden terms in the root README, cited
counts and Git whitespace/diff review. The repository link gate retains 70 known
missing-link exceptions; those pre-existing entries are not a clean whole-tree
result and were not hidden by expanding the baseline.

One source discrepancy remains outside this docs-only change:
`_vllm_route_conflict()` in [resolve-compose-stack.sh](../../../scripts/resolve-compose-stack.sh)
does not independently enforce all exclusions in
[llm-backend.sh](../../../installers/lib/llm-backend.sh). In particular, it has no WSL
check and rejects cloud but not hybrid. Installer selection and `ods mode`
protect the ordinary path; the docs now avoid claiming equivalent resolver
enforcement. Aligning those guards requires a separate code change and tests.

Earlier focused-pass verification (before the history-review expansion):

| Check | Result |
|---|---|
| Root README relative links | 54 occurrences, including 8 anchors; no missing paths or anchors |
| Edited public docs | 24 files; 489 relative links, including 35 anchors; no missing targets |
| Incoming links to edited public docs | 44 links, including 6 anchors; no missing targets |
| Existing repository file-link gate | 555 tracked Markdown documents; zero new failures, 70 known baseline exceptions |
| Forbidden-term check | Zero matches in README; zero in added public documentation text |
| Registry/phase counts | 31 bundled manifests, 170 library entries, 14 phase files |
| Windows command | README PowerShell block matches Windows Quickstart exactly |
| Git review | Whitespace check passed; documentation files only; index unchanged |

No application tests, builds, installs, GPU runs or release operations were run.
No files were committed or pushed. The missing qualification evidence remains:

- A qualified signed-source release satisfying `SIGNED_SOURCE_RELEASES.md` and
  `RELEASE_VALIDATION.md`; this checkout does not document one.
- Candidate-specific Intel Arc, AMD discrete and optional Windows fleet evidence
  where `SUPPORT-MATRIX.md` and `VALIDATION-MATRIX.md` still mark it pending.

The documentation does not turn those gaps into support or release promises.
