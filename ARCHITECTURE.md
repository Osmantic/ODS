# ODS Architecture

ODS is a local-first, self-hosted AI stack with opt-in cloud and hybrid routes.
The outer repository supplies installation entry points and CI; [`ods/`](ods/)
contains the deployable product. This guide describes current main. Source
version and release qualification are separate; see
[release channels](ods/docs/RELEASE_CHANNELS.md).

## System Architecture

The service registry contains **31 bundled manifests**. The optional extension
library has **170 service entries**; neither count means all services run on an
installation. Feature selection, hardware, dependencies and agent eligibility
determine the resolved stack.

```mermaid
graph TB
    Browser[Browser] --> Dashboard[Dashboard / Portal :3001]
    Browser --> WebUI[Optional Open WebUI :3000]
    Dashboard --> API[Authenticated dashboard API :3002]
    Dashboard --> Pixel[Qualified Pixel host runtime]
    Pixel --> Gateway[Authenticated LiteLLM :4000]
    WebUI --> Route[Configured model route]
    Route --> Gateway
    Route --> Llama[llama-server]
    Gateway --> Router[Model router when enabled]
    Router --> Llama
    Router --> VLLM[Eligible native Linux NVIDIA vLLM]
    Router --> Native[Native or external model endpoint]
    Router --> Remote[Opt-in remote route]
    API --> Host[Authenticated host agent]
    API --> Registry[Service registry and resolved Compose stack]
```

This is a routing overview, not a list of mandatory processes. LiteLLM can also
use the local/cloud/hybrid configuration without the model switchboard.
Open WebUI's route depends on installer selection. Portal uses the authenticated
ODS gateway. See [provider modes](ods/docs/architecture/ENGINE-PROVIDER-MODES.md).

## Functional Areas

### Inference Layer

| Path | Implementation and limits |
|---|---|
| Linux NVIDIA | CUDA llama.cpp; eligible catalog models can select the managed vLLM engine on native Linux in local mode |
| Linux AMD | llama.cpp Vulkan; ROCm is a separate selection. Strix Halo is supported; other discrete AMD hardware requires validation |
| Windows through WSL2 | NVIDIA inference through Docker/WSL2; AMD uses a managed Windows Vulkan process |
| Apple Silicon | Native Metal llama-server and host helpers; Docker supplies UI, ingress, sandbox and supporting services |
| Intel Arc | Experimental SYCL overlay, selected explicitly; target-hardware validation remains incomplete |
| CPU | Bounded catalog selection without an accelerator; fit does not imply interactive performance |

The [model catalog](ods/config/model-library.json) and
[selector](ods/scripts/select-model.py) determine model and context from runtime,
memory and catalog rules. Hardware tiers provide defaults and fallback values;
they are not fixed model assignments. Runtime image identities belong in the
[dependency lock](ods/config/dependency-lock.json), not a second version table here.

### Chat & UI Layer

- **Portal**, backed by Pixel, is preferred on eligible Linux/WSL2 systemd hosts
  and uses the native macOS path on Apple Silicon. Eligibility, licensing and
  readiness limits are in [PIXEL.md](ods/docs/PIXEL.md).
- **Dashboard** serves the browser UI on 3001; **dashboard-api** supplies
  authenticated status, configuration and lifecycle operations on 3002.
- **Open WebUI** is a separate, selectable chat application on 3000. It is not
  another name for Portal.
- **Hermes** remains available, including fallback hosts. Selection and retained
  configuration determine whether it is enabled.

### Optional Services

Bundled services cover search (SearXNG, Perplexica), workflows (n8n), retrieval
(Qdrant, embeddings), voice (Whisper, Kokoro TTS), image generation (ComfyUI),
privacy/observability and developer tools. Some helpers run on the host rather
than in Docker. The [bundled catalog](ods/extensions/CATALOG.md) and
[library](ods/extensions/library/README.md) define the available entries;
installation is not proof that an optional service is enabled or healthy.

## Installer Architecture

[`install-core.sh`](ods/install-core.sh) orchestrates **14 shell phase
files**, including `02b-external-services.sh`. Library modules separate hardware,
model/runtime selection, service registry, packaging, configuration and UI logic
from phase orchestration. They are not all side-effect-free functions.

| Phase | Purpose |
|---|---|
| 01 Preflight | OS/tools checks and existing-install discovery |
| 02 Detection | Hardware, sizing tier, catalog model/engine and Compose selection |
| 02b External services | Resolve reuse of external services and model endpoints |
| 03 Features | Select services and qualified agent paths |
| 04 Requirements | Check memory, disk, ports and prerequisites |
| 05 Docker | Prepare the selected container runtime and required integration |
| 06 Directories | Create installation directories and generated configuration |
| 07 DevTools | Prepare selected developer tools |
| 08 Images | Resolve and fetch required container images |
| 09 Offline | Apply the requested offline configuration |
| 10 AMD Tuning | Apply eligible AMD host tuning |
| 11 Services | Prepare selected model assets and start the resolved services |
| 12 Health | Check service readiness and complete setup hooks |
| 13 Summary | Write access URLs, shortcuts and installation summary |

macOS has a separate native installer flow; the Windows entry point prepares
Ubuntu/WSL2 and invokes the Linux path. Generated configuration has multiple
writers. Read the [installer architecture](ods/docs/architecture/INSTALLER-ARCHITECTURE.md)
and [phase contracts](ods/docs/architecture/INSTALLER_PHASE_CONTRACTS.md) before changing them.

## Docker Compose Layering

[`resolve-compose-stack.sh`](ods/scripts/resolve-compose-stack.sh) combines the
base file, selected hardware/engine/mode overlays, enabled extension files and
their applicable overlays. Dependency closure and host-native exclusions affect
the result. Use the installed `ods` CLI to operate this resolved stack; a bare
`docker compose up` does not reproduce its selection.

The [resolver contract](ods/docs/architecture/COMPOSE_RESOLVER_CONTRACTS.md) documents layer
order and constraints. The vLLM path replaces the GGUF engine and reaches it
through model-router; it does not expose a host port 8000.

## Key Execution Flows

1. **Installation:** entry point → platform installer → hardware and catalog
   selection → generated configuration → model/assets → service readiness.
   GGUF fast-start can serve a bootstrap model while the full model downloads;
   vLLM uses a verified model snapshot instead.
2. **Service startup:** `ods start` resolves enabled services and coordinates
   the appropriate container and host lifecycle.
3. **Chat:** the selected application uses its configured inference route.
   Gateway clients use `ods/current` where available, avoiding a hard-coded
   model filename. Cloud/hybrid or an explicitly selected remote route can send
   requests outside the host.
4. **Model activation:** host-owned activation proves inference identity and
   context, reconciles Portal and dependent routes, then releases admission.
   Ambiguous outcomes remain pending; see
   [model transitions](ods/docs/portal/PORTAL-MODEL-TRANSITIONS.md).
5. **Feature discovery:** dashboard-api combines manifest metadata, capability
   information and observed service state. A catalog entry alone is not runtime
   readiness evidence.

## Configuration

| Setting | Role |
|---|---|
| `GPU_BACKEND` | Selected hardware backend |
| `LLM_BACKEND` | Selected inference engine, including managed vLLM or an external route |
| `GGUF_FILE`, `LLM_MODEL`, `CTX_SIZE` | Saved model selection and context; observed runtime state remains separate |
| `ODS_MODE` | `local`, `cloud` or `hybrid` |
| `LITELLM_KEY` | Gateway authentication |
| `DASHBOARD_API_KEY` | Dashboard API owner credential |

Default browser/API ports are 3001 (dashboard), 3002 (dashboard API), 3000
(optional Open WebUI) and 4000 (LiteLLM). Container llama-server publishes
`OLLAMA_PORT`, normally 11434; native inference uses its platform-specific
endpoint. Generated port overrides take precedence. See
[`.env.example`](ods/.env.example), [ports](ods/config/ports.json) and the
[integration guide](ods/docs/INTEGRATION-GUIDE.md).

Default application bindings are loopback. Remote access, credentials, optional
services and external model routes have their own configuration and trust
boundaries; do not infer universal isolation from the port defaults.

## Extension System

Bundled entries live in `ods/extensions/services/<id>/`. `manifest.yaml` defines
identity, compatibility, dependencies, capabilities and lifecycle metadata.
Container services provide `compose.yaml` and applicable hardware overlays;
core and host-managed entries need not have a separate Compose file.

The [manifest schema](ods/extensions/schema/README.md),
[extension guide](ods/docs/development/EXTENSIONS.md) and
[swap-safe contract](ods/docs/development/SWAP-SAFE-EXTENSIONS.md) are the extension entry
points. The optional library is separate from the bundled registry.

## CI/CD

The [workflow directory](.github/workflows) contains shell/Python/PowerShell
checks, Compose and catalog validation, dashboard and Portal checks, security
checks, source-provenance checks and distro-container smoke coverage. The
11-distro smoke matrix checks package-manager/prerequisite/syntax behavior;
it does not perform full GPU installations.

Use [release validation](ods/docs/releases/RELEASE_VALIDATION.md) and the
[validation matrix](ods/docs/releases/VALIDATION-MATRIX.md) for hardware and candidate
evidence. CI success, a source version and a signed qualified release are
different claims.

## Design Principles

Keep orchestration separate from reusable modules, extend through declared
contracts, expose failures and preserve recovery evidence. For sensitive
lifecycle operations, uncertain outcomes require readback rather than blind
replay. [Contributor guidance](ods/CONTRIBUTING.md) and the
[high-risk change map](ods/docs/development/HIGH_RISK_CHANGE_MAP.md) define review and
validation expectations.
