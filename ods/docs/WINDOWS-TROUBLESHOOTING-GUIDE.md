# Windows Troubleshooting Guide for ODS

This guide covers the recommended top-level `install.ps1` → Ubuntu/WSL2 path.
Start with [Windows Quickstart](WINDOWS-QUICKSTART.md). The legacy native
PowerShell installer and `ods.ps1` are a different path; identify the installation
before using their diagnostics or cleanup commands.

## Quick Fixes (Try These First)

Gather the failing stage before changing settings. In PowerShell:

```powershell
wsl --status
wsl -l -v
docker version
```

In the selected Ubuntu distribution, from the installed ODS directory:

```bash
cd ~/ods
ods status
ods doctor
```

Replace `~/ods` with the actual runtime directory. A source checkout on a Windows
drive does not contain the generated state of an installation in Ubuntu.

## Before You Start

Use a non-elevated Windows session. The bootstrap requests administrative
permission for prerequisites when needed. It requires a qualifying Ubuntu distro,
WSL2, systemd, a non-root Linux user and Docker Desktop integration. The
[quickstart](WINDOWS-QUICKSTART.md#setup-stages) documents exact checks and restart
continuation. There is no fixed installation duration or hardware-independent
minimum that guarantees a particular model.

## Common Problems & Solutions

### PowerShell or elevation blocks setup

Use the quickstart's process-scoped execution policy and normal PowerShell window.
Do not disable UAC or change machine-wide policy to bypass the installer's user
identity checks. A UAC-disabled elevated session is unsupported by this path.

### Docker Desktop is not running or Ubuntu cannot connect

Start Docker Desktop, enable the WSL2 engine, and enable integration for the exact
Ubuntu distribution selected by setup. Inside it, verify `docker info` and
`docker compose version`. Follow the installer's retry instructions. Do not
install a second Docker Engine inside Ubuntu to fix a Docker Desktop connection.

### GPU not detected

For NVIDIA, verify the Windows driver, then the WSL view:

```powershell
nvidia-smi --query-gpu=driver_version --format=csv,noheader
wsl -d Ubuntu -- /usr/lib/wsl/lib/nvidia-smi -L
```

Substitute the selected distro name. Setup requires driver 570 or newer. Linux
NVIDIA drivers and a separately installed CUDA toolkit are not required in Ubuntu.
See [Windows WSL2 GPU Guide](setup/WINDOWS-WSL2-GPU-GUIDE.md).

### llama.cpp (`llama-server.exe`) fails during an AMD install

AMD inference runs on Windows. Check the setup error, Vulkan-device discovery,
model download verification and installation-owned scheduled task. The normal
runtime is loopback-bound and authenticated; a bare unauthenticated `/v1/models`
request can fail even when the process is healthy.

Use the [AMD placement contract](WINDOWS-QUICKSTART.md#gpu-placement) and
[migration guide](operations/MIGRATION-LEMONADE-TO-LLAMACPP.md). Do not start a second server,
replace task ownership, or copy a credential onto a command line to bypass a
failed check. An externally managed model server remains outside ODS lifecycle
control.

### Installation seems to hang or model download fails

Read the last reported stage and check free space on both the Windows storage
volume and Ubuntu filesystem. Downloads, verification, model loading and service
health are different phases. Preserve partial downloads and recovery records;
follow the installer or Models recovery message instead of deleting state.

For a container engine, `ods logs llama-server` shows inference logs; for the
gateway use `ods logs litellm`. A Windows-native AMD process has its own host
logs. A container log command cannot diagnose a process that runs outside Docker.

### Out of memory or an unusable model

Use Models to choose a fitting model/context and verify the activation result.
Close unrelated workloads where appropriate and inspect the actual runtime
memory budget. Unified memory, dedicated VRAM and WSL's memory allocation are
different budgets. Editing `LLM_MODEL` or the obsolete `MODEL_NAME` alone does
not download or safely activate a model. See [MODEL-MANAGEMENT.md](MODEL-MANAGEMENT.md).

### Port already in use

Read the generated `.env` and setup URLs inside Ubuntu. Dashboard uses 3001,
optional Open WebUI uses 3000 and LiteLLM uses 4000 by default. Do not change
`WEBUI_PORT` to 3001, which is already assigned. Native AMD setup normally selects
8080, then 18080 or 28080 if necessary. Use the documented override for the
service involved and the supported ODS lifecycle to apply it.

### Chat loads but does not answer

Check Models for actual readiness and the selected local/remote route, then the
gateway and Portal status. A running dashboard does not prove a loaded model.
Use the authenticated [integration checks](INTEGRATION-GUIDE.md); optional Open
WebUI and Portal are separate applications.

### Everything worked before a Windows or WSL restart

Restore Docker Desktop and its selected distro integration, then run a full
`ods start` inside Ubuntu. That path refreshes automatically managed WSL host
addresses. Explicit bind/host overrides are preserved; stale manual overrides
need review. A WSL shutdown interrupts all distributions, so finish or stop
active work before using it as a recovery step.

For the Docker llama.cpp engine only, the direct host address defaults to
`http://localhost:11434` (`OLLAMA_PORT`). This is separate from the authenticated
gateway and from Windows-native AMD inference.

## Existing native Windows installations

Setup detects native runtimes at `ODS_HOME` or `%USERPROFILE%\ods` and stops to avoid competing stacks. Check any older custom location yourself. No data migration or deletion is automatic. Preserve needed data and migrate/remove the old deployment before switching; removal is destructive and your explicit choice.

Manage existing native installations using their own `ods.ps1`. The native implementation remains at `ods/installers/windows/install-windows.ps1` for maintenance, not the recommended new-install path. Native commands do not manage the WSL runtime.

### Moving from v2.6.0

First establish whether v2.6.0 is native Windows or already installed inside WSL.
The new PowerShell entry point is not an automatic native-to-WSL data converter.

For **native Windows**, keep the old deployment until you have a recoverable
backup of its runtime directory, private configuration, model files and Docker
volume data, plus application-level exports of histories or workflows you need.
Record its exact version/source and startup tasks. Do not paste credentials into
diagnostic logs. Stop the old deployment with its own CLI and retire only its
verified startup entries and Compose resources before creating the WSL stack;
stopped containers can still trigger the related-install guard. Do not reset
Docker Desktop, delete unrelated volumes, or bypass the conflict guard to run
both deployments on the same ports/project.

After preserving that backup, use the old deployment's supported removal flow
if you choose to retire it. Install into the chosen Ubuntu distribution and a
Linux runtime directory. Restore supported application exports deliberately;
do not copy a native Windows `.env` wholesale into WSL because paths, endpoints
and runtime ownership differ. The installer does not automatically import old
application histories, volumes or native model registrations. Keep the backup
until Portal, required apps, model changes and a full Windows sign-in cycle are
verified. For rollback, stop the new WSL deployment first, then restore the old
version and its matching data/volumes; never start both stacks together.

For **an existing WSL installation**, rerun setup for that same distribution and
absolute Linux runtime directory. The Linux installer updates that directory and
preserves its data and secrets; retain a backup before the update. It does not
upgrade an Ubuntu 22.04 distribution in place: select a qualified Ubuntu
24.04/26.04 distribution and plan data migration separately. NVIDIA still needs
the Windows driver and Docker GPU checks described above. A successful update
does not replace the post-sign-in generation check on that computer.

To remove a native installation completely before switching (containers, Docker volumes, data and models; this cannot be undone), run from its runtime folder:

```powershell
cd $env:USERPROFILE\ods
.\ods.ps1 uninstall --force
```

## Retained Pixel sandbox after recreating Ubuntu

Removing an Ubuntu distribution does not remove images from Docker Desktop.
If Pixel reports `Shared live sandbox tag exists without an active Pixel release`,
the shared `openclaw-sandbox:bookworm-slim` tag can still belong to the previous
installation. For example, its sandbox can be built for UID 1000 while the new
Ubuntu account is UID 1001. A matching Pixel version alone is insufficient.
This is separate from the `unsafe-inspection-docker` executable-permissions error.

In the new Ubuntu terminal, run this recovery helper from your installation
folder (replace `~/ods` if you chose another folder):

```bash
bash ~/ods/scripts/recover-retired-pixel-sandbox.sh
```

The helper shows the Docker engine, exact image, Pixel version, old UID and
current UID, then checks all containers using that image, including stopped
containers. It refuses an active local Pixel release, invalid image labels,
Docker failures, consumers, or changed identities. Run it as your Ubuntu
account, without `sudo`.

No listed containers does not prove that another WSL installation has stopped
using this shared tag. Check those installations too. Type `RETIRED` only after
you have confirmed that **all old installations using the tag are retired** and
that no Docker/Pixel installation or recovery runs in parallel. Pressing Enter
or providing no input stops without changing any tags. If another installation
still uses the tag, retain it and use a separate Docker engine for the new
deployment, or retire the old deployment through its own uninstall.

After confirmation, the helper preserves the old image under
`pixel-sandbox-retained:sha256-<complete-image-id>`, rechecks the engine, image,
retention tag and consumers, and removes **only the old shared tag**. Docker
has no atomic compare-and-remove operation for shared tags, so other
installation work must remain stopped until the helper exits. It does not
remove the image by ID, prune images/volumes, reset Docker Desktop, or retag
Pixel's new candidate.

When the helper reports success, rerun the same ODS installation command.
Pixel validates and activates the new account's candidate itself. If recovery
stops, read its reason and inspect the current state; do not retry with force
or edit UID labels.

## Legacy PowerShell diagnostics

For an installation actually created by `installers/windows/install-windows.ps1`,
use its installed `ods.ps1 status` / `ods.ps1 report` from its own runtime
directory. Do not apply those paths or uninstall commands to the recommended
Ubuntu installation. Compose diagnostics can interpolate secrets; review and
redact output before sharing. Do not publish `.env`.

## Getting Help

Use [SUPPORT-BUNDLE.md](operations/SUPPORT-BUNDLE.md). Include the source revision/install
method, failing stage, Windows/WSL versions, GPU/driver, selected distro, runtime
path type and a sanitized error/report. A passed driver probe is not a passed
Portal/tool journey.

- [GitHub issues](https://github.com/Osmantic/ODS/issues)
- [Community support](https://discord.gg/4ntNp9MAwC)

## Quick Reference Commands

Run these in the installed Ubuntu environment:

```bash
ods status
ods doctor
ods logs litellm
ods start
ods stop
```

`ods update` refreshes service images. Source changes use the separate
[source-update path](operations/SOURCE-UPDATES.md); do not combine an unreviewed `git pull`
with raw Compose commands and treat that as a qualified upgrade.
