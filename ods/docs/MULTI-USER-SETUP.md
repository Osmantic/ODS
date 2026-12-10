# Serving Multiple Users from a Single ODS Install

ODS starts with local access and installation-owner controls. Sharing a chat
application does not turn the dashboard, host tools or model lifecycle into a
multi-tenant service. This guide describes the current configuration boundaries;
read [SECURITY.md](../SECURITY.md) before changing network exposure.

## Scope

Separate three decisions: who can reach an application, what authority that
application grants, and how much concurrent inference the host can sustain.
Neither a shared API key nor a reachable UI establishes per-user isolation.
ODS publishes no verified concurrent-user counts by hardware tier.

## The honest baseline

- Dashboard's local entry is 3001; its authenticated network entry is 3011.
- Optional Open WebUI uses 3000 and enables sign-in for network deployments.
- Dashboard API 3002, LiteLLM 4000 and container inference 11434 remain loopback
  bindings in their current Compose definitions. `BIND_ADDRESS` does not change
  every service.
- The installer generates credentials, including `DASHBOARD_API_KEY` and
  `LITELLM_KEY`. They have different authority and must not be shared as if they
  were ordinary chat accounts.
- The default llama.cpp slot setting is `LLAMA_PARALLEL=1`. Network access does
  not add serving capacity.

## Verify request slots and context together

Compose passes `CTX_SIZE` to `--ctx-size` and `LLAMA_PARALLEL` to `--parallel`.
With separate KV allocation, configured context is divided across slots: 65,536
with two slots provides 32,768 per request, not 65,536 each. Verify the actual
allocation through `/props` and startup `n_ctx_slot` evidence; engine versions
and unified-KV configurations can differ.

Changing slots alone can leave the router and clients advertising more context
than the engine serves. Settings displays the configured count but does not
provide an independent slot control. Retain the installed configuration unless a
coordinated change has verified memory fit, per-request context, downstream
limits and recovery. See [model management](MODEL-MANAGEMENT.md).

The managed [vLLM path](setup/VLLM-SETUP.md) has its own native Linux NVIDIA/local-only
eligibility and catalog fit rules. It is not a general Windows or macOS
concurrency upgrade, and this repo does not substantiate a universal user-count
advantage for it.

## Bind only the intended application

`--lan` selects a network bind for services that honor `BIND_ADDRESS`; it is not
a blanket exposure switch. Inspect the resolved ports and use the
[remote-access guide](TAILSCALE.md) for application-specific access.

| Surface | Default | Access boundary |
|---|---|---|
| Dashboard local | 3001 | Local owner surface |
| Dashboard network | 3011 | Authenticated owner/admin access; restrict reachability |
| Open WebUI | 3000 when enabled | Separate application accounts for network use |
| Dashboard API | 3002 | Owner operations; do not distribute its credential to chat users |
| LiteLLM | 4000 | Authenticated model gateway; loopback in bundled Compose |
| Inference engine | 11434 for container llama.cpp; platform-specific for native engines | Direct access bypasses gateway routing/authentication; no host port for managed vLLM |

Use firewall and authenticated access controls for the services intentionally
shared. Do not expose host tools or administrative APIs merely to make chat
reachable. See [integration settings](INTEGRATION-GUIDE.md) for gateway clients.

## Open WebUI accounts

For network deployments, retain `WEBUI_AUTH=true` and the persisted application
secret. Account setup and settings persistence are documented in
[Open WebUI's guide](../extensions/services/open-webui/README.md#settings-come-from-ods).
An Open WebUI account does not grant a separate ODS host identity or isolate
shared n8n workflows, retrieval stores or other optional services.

## Capacity guidance

Measure the exact model, engine, context, workload and enabled services. Include
queueing, successful task completion, errors and memory use. `ods benchmark`
provides a diagnostic, not a multi-user acceptance certificate. Avoid deriving
capacity from GPU size alone or treating old demonstrations as qualification of
current source.

## Tuning checklist

- [ ] Actual per-request context and slot count agree with router/client limits.
- [ ] Only intended application ports are reachable from the user network.
- [ ] Administrative and gateway credentials remain scoped to their authority.
- [ ] Application accounts and shared-data behavior are understood.
- [ ] The chosen workload passes representative concurrency and recovery checks.
- [ ] Evidence records source, hardware, model, configuration and skipped cases.

No public-demo visitor counts or throughput guarantees are established by this
guide. Use [release validation](releases/RELEASE_VALIDATION.md) for candidate claims and
[container tuning](operations/container-performance-tuning.md) for the supported opt-in
llama.cpp settings.
