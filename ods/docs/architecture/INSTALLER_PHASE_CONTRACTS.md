# Installer Phase Contracts

[Architecture index](README.md) · [Documentation index](../README.md)

ODS's Linux installer is an ordered, sourced Bash pipeline. This
document records the operational contract for each phase so maintainers and fork
operators can review changes without rediscovering the installer from scratch.

For the file map and mod recipes, see
[INSTALLER-ARCHITECTURE.md](INSTALLER-ARCHITECTURE.md).

## Global Rules

- Installer libraries in `installers/lib/*` should define functions and
  constants only.
- Phase files in `installers/phases/*` execute when sourced.
- Phases share one Bash namespace through `install-core.sh`.
- A phase should mutate only the surfaces it owns.
- Re-running the installer should preserve generated secrets and user data
  unless a force/reset path explicitly says otherwise.
- Linux, macOS, Windows, host-agent, and bootstrap-upgrade writers must stay in
  sync for shared generated config.
- Internal implementation phases map to six stable user-facing ODSGATE phases.
  Refactoring the internal pipeline must not silently renumber that journey.
- UI presentation must not change phase exit codes, error propagation,
  interrupt behavior, structured progress records, or log evidence.
- Non-TTY, CI, GUI, and `NO_COLOR` paths must be deterministic and free of
  screen clearing, terminal bells, and cursor-motion animation.

## Phase Contracts

| Phase | Owns | Inputs | Outputs / mutations | Idempotency expectation | Common failure modes |
|---|---|---|---|---|---|
| 01 preflight | User, OS, shell, basic command checks | CLI flags, host OS, current user | Early warnings/errors, phase state | Safe to rerun | Unsupported shell, root/admin mismatch, missing base tools |
| 02 detection | Hardware, engine and catalog selection | GPU tools, CPU/RAM, backend contracts, retained state | Tier, llama.cpp/vLLM choice, model/context, compose hints | Preserve valid active selection unless explicitly reselected | Missing drivers, insufficient fit, incompatible route |
| 02b external services | Discovery and validation of owner-run model services | Explicit provider flags, retained route, local discovery | Verified external route or managed-local selection | Preserve ownership; never stop an owner-run provider | Unreachable endpoint, authentication failure, missing model or failed completion |
| 03 features | Feature/profile selection | CLI flags, non-interactive mode, defaults | Enabled service/profile choices | Preserve explicit user choices | Interactive prompt in automation, invalid feature combo |
| 04 requirements | Resource and port preflight | Tier, selected services, disk/RAM/ports | Warnings or blocking errors | Safe to rerun | Port conflict, low disk, low memory, stale service holding a port |
| 05 docker | Docker and runtime prerequisites | OS/package manager, GPU backend | Docker, Compose, GPU runtime packages | Do not reinstall unnecessarily | Package repo failure, daemon unavailable, NVIDIA/ROCm toolkit mismatch |
| 06 directories | Filesystem layout and generated config | Repo path, `.env.example`, selected services | Install dirs, `.env`, generated config, data dirs | Preserve secrets and user state | Permission mismatch, stale generated config, missing data dirs |
| 07 devtools | Optional developer tools and host helpers | `ENABLE_DEVTOOLS`, `ENABLE_OPENCODE`, user shell | Opt-in Codex/Claude CLIs, separate OpenCode, host agent and mDNS | Preserve installed binaries when CLIs are disabled | Network failure, unsupported host shell |
| 08 images | Image pull/build plan | Compose set, service manifests, GPU backend | Pulled/built images | Resume pulls/builds where possible | Registry failure, source build timeout, bad image tag |
| 09 offline | Offline/air-gapped helpers | Offline flags, cached assets | Offline cache/config | Safe when disabled | Missing cache, stale artifact checksum |
| 10 AMD tuning | AMD APU host tuning | AMD detection, privileges | sysctl/modprobe/GRUB/tuned changes | Avoid duplicate host config | Insufficient privilege, unsupported kernel/ROCm state |
| 11 services | Engine/model preparation, eligible GGUF bootstrap and stack launch | Compose set, model catalog, `.env` | Verified model artifacts, runtime config, running services | Preserve existing models and secrets | Compose invalid, model download failure, slow health transition |
| 12 health | Service linking and post-start readiness | Running stack, expected ports, generated config | Health verdicts, Perplexica/STT setup | Extend or defer when a model swap is active | Slow model load, route unavailable, optional service disabled |
| 13 summary | User-facing completion output | Install state, hostnames, service URLs | Summary JSON, shortcuts, setup output | Regenerate safely | Bad hostname, shortcut failure, stale URL |

## Required Validation By Phase

| Changed area | Minimum validation |
|---|---|
| Phase syntax only | `bash -n installers/phases/<phase>.sh` plus `git diff --check` |
| Detection or tier logic | hardware-class tests, model selector tests, platform truth table review |
| Requirements or ports | port contract tests and `.env` schema validation |
| Docker/runtime setup | distro smoke plus relevant GPU/backend lane |
| Generated config | `python scripts/validate-generated-configs.py` |
| Compose launch | compose resolver validation and at least one install/lifecycle lane |
| Health/lifecycle | idempotent reinstall, `ods restart`, and `ods doctor` |
| Summary/setup output | install smoke plus UI/setup-card sanity when applicable |
| Installer UI, phase headings, or completion copy | UI unit tests; plain/non-TTY escape scan; Linux dry-run; PowerShell and macOS renderer parity |

For operational code, use [HIGH_RISK_CHANGE_MAP.md](../development/HIGH_RISK_CHANGE_MAP.md)
and [RELEASE_VALIDATION.md](../releases/RELEASE_VALIDATION.md) to decide whether focused
checks are enough.

## Generated Config Synchronization

If a phase writes `.env`, LiteLLM, Hermes, OpenCode, Perplexica, model routing,
or service URLs, check all writer paths:

- Linux installer;
- macOS installer;
- Windows installer;
- bootstrap upgrade;
- host-agent activation or repair;
- dashboard-api management routes.

Generated config regressions often happen when only one platform writer is
updated.

## Reinstall Contract

An idempotent reinstall should:

- keep user secrets;
- keep downloaded models when valid;
- keep runtime data under `data/`;
- refresh generated config when source contracts changed;
- recover services after compose or model health delays;
- exit non-zero only when the installed product is not recoverable or an
  explicit blocking preflight fails.

If a reinstall fails but `ods restart` and `ods doctor` pass immediately
afterward, investigate health budgets and phase handoff timing before assuming
the runtime is broken.
