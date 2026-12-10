# Windows Installation Walkthrough

The recommended Windows path starts in **normal PowerShell** and installs ODS
inside Ubuntu/WSL2 with Docker Desktop. Use the copyable block in
[Windows Quickstart](WINDOWS-QUICKSTART.md#start-in-windows-powershell); it invokes
the top-level `install.ps1`, not the legacy `installers/windows/install-windows.ps1`.

The default download is unsigned development `main`. Read
[installer trust](INSTALLER_TRUST.md) before running it. The historical `v3.0.0`
tag is not a qualified signed-source alternative.

## Step 1: Prepare Windows and Ubuntu

Start from a non-elevated user session. The bootstrap requests elevation for
Windows prerequisites separately, and can arrange a continuation after the
required restart. It checks capacity, virtualization, WSL version, a qualified
Ubuntu release, a non-root Linux user and systemd.

The default distro is Ubuntu 24.04 when no qualifying Ubuntu exists. If more
than one eligible distro exists, use the bootstrap's `-Distro` choice. Do not
replace an existing distro to resolve ambiguity. The quickstart describes the
supported Ubuntu versions, reuse rules and continuation file.

## Step 2: Prepare GPU access

- **NVIDIA:** install the compatible Windows driver (the bootstrap requires
  570 or newer), then verify it is visible inside the chosen Ubuntu distro.
  Do not install a Linux GPU driver or Container Toolkit for Docker Desktop.
- **AMD:** ODS uses a managed Windows `llama-server.exe` Vulkan runtime. It is
  authenticated, tied to the installation, and reached through the ODS gateway.
  This is not AMD passthrough into WSL containers. A fresh setup without a usable
  device/model fit can retain the CPU route.

See [GPU placement](WINDOWS-QUICKSTART.md#gpu-placement) and
[Windows GPU diagnostics](setup/WINDOWS-WSL2-GPU-GUIDE.md).

## Step 3: Connect Docker Desktop

Enable its WSL2 backend and integration for the selected Ubuntu distribution.
Start Docker Desktop and let the bootstrap check `docker info` and
`docker compose version` inside Ubuntu. If integration is missing, follow its
prompt; the bootstrap does not silently rewrite Docker settings.

## Step 4: Run ODS Installer

Run the [quickstart PowerShell block](WINDOWS-QUICKSTART.md#start-in-windows-powershell).
Fresh installs select Portal and disable Hermes; reruns preserve an added Hermes
selection. Model selection uses the catalog and measured hardware. Download and
startup time depend on selected assets and bandwidth.

### Important: repo checkout vs runtime directory

The extracted Windows source is a bootstrap checkout. The running ODS directory
is normally `~/ods` **inside Ubuntu**. Generated `.env`, Linux-side configuration
and Compose state belong there. AMD's managed Windows model store and scheduled
task are separate, as described in the quickstart.

Open the selected Ubuntu distribution to operate the installation:

```bash
cd ~/ods
ods status
ods logs litellm
```

Use your actual installed path when it differs. The old `%USERPROFILE%\ods` and
`ods.ps1` instructions apply only to legacy installations; they do not operate
the current Ubuntu installation.

## Step 5: Verify Installation

Open **http://localhost:3001** for the dashboard and Portal. Optional Open WebUI
uses **http://localhost:3000** when enabled. Respect the URLs printed by setup
when ports were overridden.

Check Models for the active runtime/model and complete a real chat. A downloaded
GGUF, configured model name or running container alone does not prove successful
inference. If fast-start is active, the bootstrap model can answer while the
selected full model downloads; promotion still needs runtime verification.

## Step 6: Run Diagnostics

Inside the selected Ubuntu installation:

```bash
ods doctor
ods status
```

Use [support-bundle guidance](operations/SUPPORT-BUNDLE.md) for shareable diagnostics. Review
logs and reports for secrets before sharing. The
[post-install checklist](setup/POST-INSTALL-CHECKLIST.md) covers route and service checks.

## Common First-Run Issues

| Symptom | Next check |
|---|---|
| Docker cannot be reached from Ubuntu | Docker Desktop engine and integration for this exact distro |
| NVIDIA visible only in Windows | WSL2 version and Windows driver; see the GPU guide |
| AMD model unavailable | Managed Windows runtime/task and authenticated route, not `nvidia-smi` |
| Port already in use | Generated `.env` and installed URLs; 3001 already belongs to the dashboard |
| Model download or switch interrupted | Models status and recovery; preserve journals and existing weights |

See [Windows troubleshooting](WINDOWS-TROUBLESHOOTING-GUIDE.md).

## Next Steps

Run `ods start`, `ods stop`, `ods status` and `ods logs <service>` inside Ubuntu.
`ods update` updates service images; source updates have a separate
[source-update contract](operations/SOURCE-UPDATES.md). Use
[model management](MODEL-MANAGEMENT.md) for model changes instead of editing a
model name and restarting arbitrary containers.

## Uninstall

Use the installed Linux uninstaller from Ubuntu after stopping active work and
reviewing what to retain. See the [Windows uninstall instructions](WINDOWS-QUICKSTART.md#uninstall-wsl-ods).
`--keep-data` does not retain `.env` or generated configuration; preserve needed
settings securely before removal. Do not apply legacy PowerShell cleanup to the
current WSL installation or unregister the whole Ubuntu distribution as a shortcut.

For an older native deployment only, `.\ods.ps1 uninstall --force` is destructive.
Follow the [legacy backup and removal procedure](WINDOWS-TROUBLESHOOTING-GUIDE.md#existing-native-windows-installations)
before using it; it does not uninstall the current WSL deployment.
