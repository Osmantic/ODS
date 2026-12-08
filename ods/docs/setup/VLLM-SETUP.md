# Managed vLLM on Linux NVIDIA

[Setup index](README.md) · [Documentation index](../README.md)

ODS includes a managed vLLM engine for eligible native Linux NVIDIA hosts.
The installer selects from the [model catalog](../../config/model-library.json),
downloads a verified local snapshot and configures the
[vLLM compose overlay](../../docker-compose.vllm.yml). It replaces the in-stack
llama-server; it is not a separately enabled extension.

[Documentation index](../README.md) · [Engine ownership and routing](../architecture/ENGINE-PROVIDER-MODES.md) · [GGUF model management](../MODEL-MANAGEMENT.md)

## Eligibility and model selection

A fresh local install considers vLLM when a catalog model fits one supported
GPU and its configured allocation fits free GPU memory. The selector considers
compute capability, architecture, catalog priority and memory; adding the memory
of several GPUs does not satisfy the single-GPU requirement.

| Catalog model | Compute capability | Minimum memory on one GPU | Context target |
|---|---|---|---|
| Qwen 3.8 Flash Next NVFP4 | 10.0 / 10.3 | 155 GiB | 131,072 |
| GLM 5.3 Flash NVFP4 | 10.0 / 10.3 | 239 GiB | 131,072 |
| Qwen 3.6 35B A3B NVFP4 | 12.0 | 50 GiB | 131,072 |

The Qwen 3.6 entry reserves half of the selected GPU. Other entries use the
default 0.90 allocation unless the catalog overrides it. These are selector requirements, not performance benchmarks
or new hardware qualification claims; see the [support matrix](../SUPPORT-MATRIX.md).

WSL, macOS, non-NVIDIA GPUs, cloud/hybrid mode, gateway-only installs and
host-native/external model routes cannot use this managed engine. Those routes
continue to use their own supported provider.

## Install and rerun behavior

Use the normal [Linux install path](../../QUICKSTART.md). On Linux, the installer
also accepts these explicit choices from a source checkout:

```bash
./install.sh --llm-backend vllm
./install.sh --llm-backend llama-server
```

Explicit vLLM selection must pass the same fit and route checks. An existing
llama.cpp installation keeps its engine and model on a normal rerun; use an
explicit backend choice or `--reselect-model` to request a new recommendation.
A vLLM rerun re-evaluates the retained vLLM path. Back up configuration before
changing an existing installation's engine.

vLLM downloads the full model snapshot before starting; the small-GGUF bootstrap
path does not apply. GGUF tier swaps and Hugging Face GGUF imports are not a
vLLM model-switch mechanism.

## Runtime and endpoints

The compose resolver layers base, NVIDIA and vLLM configuration with the enabled
extension services. It disables `llama-server`, assigns one GPU by UUID and
points model-router at `vllm-server:8000` on the internal ODS network. There is
**no published host port 8000**. Apps continue through the configured ODS route;
the authenticated LiteLLM gateway is available at `http://localhost:4000/v1`.

The installer writes these values to `.env`:

| Variable | Purpose |
|---|---|
| `LLM_BACKEND=vllm` | Engine selection |
| `VLLM_MODEL_DIR` | Snapshot directory under `data/models/` |
| `VLLM_SERVED_MODEL` | Served model identifier |
| `VLLM_GPU_UUID` | Selected GPU |
| `VLLM_GPU_MEMORY_UTILIZATION` | Catalog GPU allocation |
| `VLLM_ARGS` | Catalog runtime arguments, including context |
| `VLLM_IMAGE` | Digest-pinned image from the dependency lock |

The container loads weights read-only, keeps kernel caches in `data/vllm/cache`,
and disables Hugging Face network access and vLLM usage statistics. Initial
kernel compilation can be long: both the engine readiness timeout and Compose
healthcheck start period allow up to an hour. This is a timeout budget, not a
promised startup duration.

## Operations and evidence

Use `ods status` and the Dashboard to inspect the running stack. For engine logs:

```bash
docker logs --tail 100 ods-vllm-server
```

Do not use a standalone `docker compose up` recipe that omits the resolver's
layers. Installer selection and `ods mode` keep managed vLLM in local mode; hybrid
routing is not qualified. The resolver does not independently repeat every
installer exclusion; see [Compose Resolver Contracts](../architecture/COMPOSE_RESOLVER_CONTRACTS.md).

The selection rules are in [llm-backend.sh](../../installers/lib/llm-backend.sh),
[select-model.py](../../scripts/select-model.py) and the catalog. Runtime wiring is
in [resolve-compose-stack.sh](../../scripts/resolve-compose-stack.sh) and the
overlay linked above. Release claims still require candidate-specific evidence
under [Release Validation](../releases/RELEASE_VALIDATION.md).
