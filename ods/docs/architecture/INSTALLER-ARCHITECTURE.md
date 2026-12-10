# Installer Architecture

[Architecture index](README.md) · [Documentation index](../README.md)

The ODS installer uses focused library modules, the shared service registry,
and 14 ordered phase files (including `02b-external-services.sh`). This guide is the map for
understanding, changing, and reviewing install behavior without missing a
parallel Linux/macOS/Windows or upgrade-time writer.

Model selection reads [model-library.json](../../config/model-library.json) through
[select-model.py](../../scripts/select-model.py); eligible native Linux NVIDIA
hosts can select [vLLM](../setup/VLLM-SETUP.md). Existing engine/model state and provider
ownership constrain reruns.

For the per-phase ownership and validation contract, see
[INSTALLER_PHASE_CONTRACTS.md](INSTALLER_PHASE_CONTRACTS.md).

## Directory Tree

The library entries below are a navigation subset; the phase list is complete.
The current tree is in [installers/lib](../../installers/lib/) and
[installers/phases](../../installers/phases/).

```
installers/
  lib/                        # Reusable library modules
    constants.sh              #   Colors, paths, VERSION, timezone detection
    logging.sh                #   log(), success(), warn(), error(), install_elapsed()
    ui.sh                     #   CRT theme: typing effects, spinners, boot splash, lore
    sudo.sh                   #   privilege escalation helpers
    detection.sh              #   GPU detection, capability profiles, backend contracts, secure boot fix
    host-arch.sh              #   host architecture detection and normalization
    tier-map.sh               #   resolve_tier_config() — tier fallback model/GGUF/context
    llm-backend.sh            #   Managed llama.cpp/vLLM engine eligibility
    installed-feature-state.sh # Preserve choices and select eligible Portal defaults
    docker-images.sh          #   image pull/build planning
    compose-select.sh         #   resolve_compose_config() — compose overlay files + flags
    compose-failure-report.sh #   useful diagnostics when compose fails
    readiness-summary.sh      #   post-start readiness output
    packaging.sh              #   package-manager abstraction helpers
    python-runtime.sh         #   python/python3 discovery and bootstrap
    progress.sh               #   phase progress reporting
    amd-topo.sh               #   AMD topology helpers
    background-tasks.sh       #   async task helpers
    bootstrap-model.sh        #   bootstrap model selection helpers
    nvidia-topo.sh            #   NVIDIA topology helpers
    path-utils.sh             #   portable path helpers
  phases/                     # Sequential install steps — execute on source
    01-preflight.sh           #   Root/OS/tools checks, existing installation check
    02-detection.sh           #   Hardware detection → tier assignment → compose config
    02b-external-services.sh  #   Validate/offer host Ollama or LM Studio reuse
    03-features.sh            #   Interactive feature selection menu
    04-requirements.sh        #   RAM, disk, GPU, and port availability checks
    05-docker.sh              #   Install Docker, Docker Compose, NVIDIA Container Toolkit
    06-directories.sh         #   Create dirs, copy source, generate .env, configure services
    07-devtools.sh            #   Install Claude Code, Codex CLI, OpenCode
    08-images.sh              #   Build image pull list and download all Docker images
    09-offline.sh             #   Configure M1 offline/air-gapped operation
    10-amd-tuning.sh          #   AMD APU sysctl, modprobe, GRUB, and tuned setup
    11-services.sh            #   Prepare selected engine/model, generate runtime config, launch stack
    12-health.sh              #   Verify services responding, configure Perplexica, pre-download STT
    13-summary.sh             #   URLs, desktop shortcut, sidebar pin, summary JSON
install-core.sh               # Orchestrator: trap → source libs → parse args → source phases
lib/service-registry.sh       # Shared service manifest/port registry loaded by installer + CLI
```

## How It Works

**Libraries share functions and constants.** Follow their declared dependencies
and source order; for example, `logging.sh` uses color codes from `constants.sh`.
The phase contract requires libraries to avoid operational side effects when
sourced. Review a module and its imports before using it outside the orchestrator.

**Phases execute immediately when sourced.** Each file in `phases/` is a
self-contained install step that runs its logic the moment `source` evaluates it.
Phases rely on the functions defined by `lib/` and on global variables set by
earlier phases (e.g., phase 04 checks the GPU tier assigned by phase 02).

**The orchestrator is thin.** `install-core.sh` sets up interrupt traps, sources
the library modules and `lib/service-registry.sh`, parses CLI arguments, then
sources the 14 phase files in order. All files share one global bash namespace —
everything is sourced, not exec'd.

## Presentation Contract

The 14 Linux implementation phase files are intentionally presented to users as six
stable macro phases: preflight, feature selection, Docker/setup, module
downloads, service launch, and verification. Windows maps its internal setup
steps onto the same six-phase journey; macOS already exposes six phases. Adding
or splitting an implementation phase must not renumber the user journey without
an explicit installer-UX review.

`ODS_UI_MODE` controls presentation without changing installer behavior:

- `auto` (default) enables the green/magenta ODSGATE sequence only in an
  interactive terminal;
- `cinematic` forces the cinematic layout for an interactive capture;
- `plain` emits deterministic one-line output.

`--non-interactive`, `NO_COLOR`, and `ODS_INSTALLER_GUI=1` always select plain
behavior. In the default `auto` mode, `TERM=dumb`, `CI`, and redirected stdout
also select plain behavior; `cinematic` is the explicit operator override for
an interactive capture. Plain mode never clears the screen, rings the terminal
bell, or emits cursor-motion animation. Detailed operational messages remain in
the install log during cinematic runs; warnings and errors stay visible.
`ODS_INSTALLER_GUI=1` also turns on the structured `ODS_PROGRESS` lines
(`installers/lib/progress.sh`) for a graphical front end. None ships today:
the unsupported Tauri desktop installer was removed.

Long-wait lore and completion assurances must reflect the active runtime mode.
Local mode may describe local inference; cloud and external-endpoint modes must
disclose that the configured provider or endpoint can receive traffic. Do not
add absolute privacy, telemetry, subscription, rate-limit, or data-residency
claims unless the selected configuration proves them.

## File Header Convention

Every module uses a standardized header:

```bash
#!/bin/bash
# ============================================================================
# ODS Installer — <Module Name>
# ============================================================================
# Part of: installers/lib/   (or installers/phases/)
# Purpose: <one-line description>
#
# Expects: <comma-separated list of globals/functions this file reads>
# Provides: <comma-separated list of globals/functions this file defines>
#
# Modder notes:
#   <when and why you'd edit this file>
# ============================================================================
```

| Field | Meaning |
|-------|---------|
| **Purpose** | What this file does in one line |
| **Expects** | Globals and functions that must already exist when this file is sourced |
| **Provides** | Globals and functions this file creates for later files to use |
| **Modder notes** | Plain-English hint for customizers |

If you add a new file, copy this template. The `Expects` / `Provides` chain is
how you trace data flow without reading every line.

## Mod Recipes

Common customizations and exactly where to make them:

| Recipe | What to edit | How |
|--------|-------------|-----|
| **Add a hardware tier** | `lib/tier-map.sh` + `lib/detection.sh` | Add a `case` in `resolve_tier_config()` (tier-map.sh) and a detection path in `detection.sh`. Also update `lib/compose-select.sh` if a new compose overlay is needed, and add the tier to `QUICKSTART.md` and `README.md` hardware tables. |
| **Swap CRT theme colors** | `lib/constants.sh` | Change the ANSI escape code variables (`GRN`, `AMB`, `RED`, etc.) near the top |
| **Change lore messages** | `lib/ui.sh` | Edit the mode-specific `ODS_LOCAL_LORE_MESSAGES[]`, `ODS_CLOUD_LORE_MESSAGES[]`, and `ODS_EXTERNAL_LORE_MESSAGES[]` arrays together |
| **Change boot splash** | `lib/ui.sh` | Edit the `show_stranger_boot()` function — it renders the CRT startup sequence |
| **Skip a phase** | `install-core.sh` | Comment out or remove the `source` line for that phase (e.g., remove phase 07 to skip dev tools) |
| **Add a new phase** | `installers/phases/` | Create a numbered `.sh` file with the standard header, then add a `source` line in `install-core.sh` in the right order |
| **Swap inference backend** | `lib/compose-select.sh` | Change the compose overlay logic in `resolve_compose_config()` to point at different compose files |
| **Change model downloads** | `phases/11-services.sh` | Edit the GGUF download logic or add new model files |
| **Add a service health check** | `phases/12-health.sh` | Add a new `check_service()` call for your service |
| **Change minimum requirements** | `phases/04-requirements.sh` | Adjust RAM/disk/VRAM thresholds per tier |

## Generated Config Writers

When a bug involves generated config, check every writer before calling the fix
done. This is the most common way install-time surprises survive a patch.

| Config surface | Linux writer | macOS writer | Windows writer | Upgrade/runtime writer |
|----------------|--------------|--------------|----------------|------------------------|
| `.env` and core ports/secrets | `phases/06-directories.sh` | `installers/macos/lib/env-generator.sh` | `installers/windows/lib/env-generator.ps1` | `ods config`, `ods update`, installer re-runs |
| OpenCode config | `phases/07-devtools.sh` | `installers/macos/install-macos.sh` | `installers/windows/lib/opencode-config.ps1` | `scripts/update-windows-opencode-config.ps1`, `scripts/bootstrap-upgrade.sh` |
| LiteLLM config for a Windows `llama-server.exe` (`config/litellm/local.yaml`) | `phases/06-directories.sh` through `scripts/render-runtime-configs.py` (Portal) | n/a | `installers/windows/lib/env-generator.ps1` | `scripts/bootstrap-upgrade.sh` |
| Perplexica config | `phases/12-health.sh`, `phases/13-summary.sh` | `installers/macos/lib/env-generator.sh`, `installers/macos/install-macos.sh` | `installers/windows/lib/env-generator.ps1`, `installers/windows/install-windows.ps1` | `scripts/bootstrap-upgrade.sh`, `scripts/repair/repair-perplexica.sh` |
| Hermes config | `phases/11-services.sh`, `scripts/patch-hermes-config.py` | `installers/macos/install-macos.sh` | `installers/windows/phases/06-directories.ps1` | `scripts/bootstrap-upgrade.sh`, `bin/ods-host-agent.py` |
| External text/chat route | `phases/02b-external-services.sh`, `phases/06-directories.sh` | Not installer-managed | Not installer-managed | Linux installer re-runs |

Recent examples: OpenCode must use `LITELLM_KEY` when it reaches the model
through LiteLLM, which enforces auth, while direct llama-server paths keep
`no-key`; the LiteLLM config for a Windows `llama-server.exe` must keep
`extra_body.chat_template_kwargs.enable_thinking: false` and name the server
key only by reference (`os.environ/LLAMA_SERVER_API_KEY`) in every writer;
Perplexica's persisted `defaultChatModel` must be refreshed after bootstrap
hot-swap.

Linux external-LLM reuse is an explicit topology choice, not ambient discovery
state. Interactive installs may offer a matching Ollama or LM Studio model;
non-interactive installs adopt one only with `--reuse-external-llm` or an
explicit URL/provider/model tuple. Phase 02b validates the host endpoint, phase
06 writes both host-facing and container-facing routes, phase 11 omits managed
llama-server/model-router and duplicate downloads, and phase 12 proves the
configured model through host and container completion requests. A rerun with
`--no-external-llm` clears those routes and restores managed inference.

## Cross-Platform Architecture

What's shared vs platform-specific across the installer:

| Layer | Shared | Platform-specific |
|-------|--------|-------------------|
| Colors, version, paths | `lib/constants.sh` | `installers/macos/lib/constants.sh`, `installers/windows/lib/constants.ps1` |
| Logging | `lib/logging.sh` | macOS and Windows UI helpers |
| CRT UI / spinners | `lib/ui.sh` | `installers/macos/lib/ui.sh`, `installers/windows/lib/ui.ps1` |
| GPU detection | `lib/detection.sh`, topology helpers | Backend contract JSONs (`config/backends/`) |
| Tier → model mapping | `lib/tier-map.sh` | — |
| Compose selection | `lib/compose-select.sh` | Per-backend compose overlays |
| Package management | `lib/packaging.sh`, `lib/python-runtime.sh` | apt/dnf/pacman/zypper/brew/PowerShell equivalents |
| Pre-flight checks | `phases/01-preflight.sh` | — |
| Docker setup | `phases/05-docker.sh` | NVIDIA Container Toolkit vs ROCm |
| AMD system tuning | — | `phases/10-amd-tuning.sh` (AMD only) |
| Health checks | `phases/12-health.sh` | Port/service differences per backend |

## Testing Your Mods

### Syntax check all installer files

```bash
for f in installers/lib/*.sh installers/phases/*.sh install-core.sh; do
  bash -n "$f"
done
```

If any file has a syntax error, `bash -n` will print the file name and line number.

### Dry-run (no actual installs)

```bash
bash install-core.sh --dry-run --non-interactive --skip-docker --force
```

This walks through every phase, printing what would happen without making changes.

### Smoke tests

```bash
bash tests/smoke/linux-nvidia.sh
bash tests/smoke/linux-amd.sh
bash tests/smoke/wsl-logic.sh
bash tests/smoke/macos-dispatch.sh
```

### Full validation suite

```bash
bash scripts/simulate-installers.sh
bash tests/integration-test.sh
```

## See Also

- [CONTRIBUTING.md](../../CONTRIBUTING.md) — Contributor validation checklist
- [EXTENSIONS.md](../development/EXTENSIONS.md) — Adding Docker services (not installer mods)
- [BACKEND-CONTRACT.md](BACKEND-CONTRACT.md) — Backend runtime contract format
- [INSTALLER_PHASE_CONTRACTS.md](INSTALLER_PHASE_CONTRACTS.md) - Phase
  ownership, idempotency, and validation expectations
