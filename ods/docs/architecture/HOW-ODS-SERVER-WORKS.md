# ODS — A Friendly Guide

[Architecture index](README.md) · [Documentation index](../README.md)

ODS sets up a local AI stack on hardware you control. It brings together a model
server, a browser interface, a Dashboard and optional services for tasks such as
voice, search and automation. It is for people who want to run and maintain
those tools together without configuring every connection by hand.

[Documentation index](../README.md) · [Quick Start](../../QUICKSTART.md) · [Project overview](../../../README.md)

## What We're Actually Talking About

The model generates answers. The surrounding software lets you talk to it,
manage its files and connect it to other tools. ODS installs and configures those
parts, then provides health checks and management commands.

Local inference runs on your machine. Cloud/hybrid mode and remote providers are
explicit choices. Web search, connectors and workflows can contact external
services even while the model itself runs locally.

## The Team in the Building

| Part | What it does |
|---|---|
| Model server | Runs a catalog-selected model with llama.cpp, or vLLM on eligible Linux NVIDIA hosts |
| Dashboard and API | Show services, model choices, configuration and health |
| Portal / Pixel | Provide the tool-using assistant on qualified Linux/WSL2 and native macOS installs |
| Open WebUI | Provides browser chat on other hosts, or alongside Portal when selected |
| LiteLLM and model-router | Connect enabled apps to the configured model route |
| Optional services | Add voice, document retrieval, workflows, search, image generation and other functions |

Core installs are deliberately small. The [bundled registry](../../extensions/services/)
and [optional library](../../extensions/library/services/) describe additional
services; availability depends on backend and dependencies. See
[Pixel](../PIXEL.md) for agent eligibility and its ODS-only license grant.

## How the Installer Works

The installer checks prerequisites, measures hardware, selects a model and
context from the catalog, records configuration and starts the selected services.
Its Linux implementation has library modules and 14 ordered phase files.
macOS and Windows have platform entry points with their own native runtime work.

Model selection is not a fixed mapping from RAM size to a model name. It accounts
for architecture, runtime, memory class and context overhead. Eligible llama.cpp
installs can start a small model while a larger one downloads. Managed vLLM and
host-native Windows inference do not use that bootstrap path.

The public one-liner follows unsigned development `main`. The historical
`v3.0.0` tag is affected by the critical security advisory and is not an eligible verified
release. Read [Installer Trust](../INSTALLER_TRUST.md) before choosing a source.

## Living With It Day to Day

Open the address printed by the installer: normally the Dashboard at
`http://localhost:3001`, with Portal at `/pixel` on eligible hosts. Open WebUI
uses `http://localhost:3000` when enabled.

Use Dashboard → Models to inspect model fit and app compatibility. For routine
operations, `ods status`, `ods logs <service>` and `ods restart` use the installed
configuration. On Windows, run them inside the Ubuntu distribution used by the
installer. See the [post-install checklist](../setup/POST-INSTALL-CHECKLIST.md).

`ods update` refreshes the installed container images; it is not a source-code
upgrade. Follow the platform update guidance for code changes, especially an
existing native macOS Portal installation. Back up configuration as well as data.

## The Architecture That Makes It All Work

Linux layers a base Compose stack, GPU/engine overlays and enabled extension
fragments. The resolver keeps those layers consistent for lifecycle commands.
macOS runs inference and Pixel natively with Docker supporting services. Windows
uses Docker Desktop and Ubuntu/WSL2; the AMD model server runs natively on Windows.

Containers still share host resources, and persistent data survives many
container operations. Use the ODS uninstaller for removal and review its
retention options. Removing a container is not the same as removing all its data.

See [Installer Architecture](INSTALLER-ARCHITECTURE.md),
[Engine Provider Modes](ENGINE-PROVIDER-MODES.md) and
[Extensions](../development/EXTENSIONS.md) for the implementation contracts.

## What Happens When You Ask a Question

The selected interface sends your request through its configured model route.
The model generates an answer. If an agent uses an enabled tool, that tool has
its own permissions and destination; a local model does not make an external
search or API call stay on the machine.

Optional voice services transcribe or synthesize audio. Optional document
retrieval supplies relevant text. These features must be selected and healthy;
they are not all started by a Core install.

## Why This Matters Beyond the Technology

Local execution gives you control over model placement and stored data. You
still need to choose integrations, maintain access controls and verify backups.
ODS does not make a regulatory compliance or universal privacy guarantee for a
deployment. Its default published ports bind to loopback; remote access needs
explicit configuration.

## Making It Your Own

The installed `.env` records service choices, routes and generated secrets.
Use Dashboard settings and documented commands where available so changes reach
all dependent services. Keep secrets out of shared logs and bug reports.

To add a service, follow the manifest and compose contract in
[Extensions](../development/EXTENSIONS.md). Enable it with `ods enable <service>`, then start
it with `ods start <service>`. Dependencies, ports, health checks and supported
backends must agree; merely copying an arbitrary container does not prove fit.

## What You Need to Get Started

ODS supports Linux NVIDIA and AMD Strix Halo, Apple Silicon macOS, and Windows
through WSL2 and Docker Desktop. Intel Arc is experimental; AMD discrete GPUs
need further validation. The [Support Matrix](../SUPPORT-MATRIX.md) defines the
support status separately from model size, speed and candidate validation.

Docker and sufficient model/image storage are required. Model memory includes
weights, context and runtime overhead; unified memory is shared with the OS.
Use [Hardware Sizing](../setup/HARDWARE-GUIDE.md) and the current catalog instead of a
fixed buying recommendation or promised user count.

## The Bigger Picture

ODS supplies the integration and management layer around separately maintained
models and services. Original ODS code is Apache-2.0; Pixel, models and bundled
components retain their own terms. Review [Licensing](../../LICENSING.md) and the
[release channels](../RELEASE_CHANNELS.md) when deciding what to deploy.
