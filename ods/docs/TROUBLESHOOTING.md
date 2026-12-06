# ODS Troubleshooting

Common issues and solutions.

## Web Search Cannot Embed Retrieved Pages

Open WebUI web search normally embeds retrieved pages. If the optional embeddings
service is not installed and no external embedding provider is configured, search
can fail with "Failed to embed and store the retrieved web pages."

To use search without an embedding provider, enable
`BYPASS_WEB_SEARCH_EMBEDDING_AND_RETRIEVAL` in ODS Settings and apply the change.
This recreates Open WebUI and keeps the setting in the installation configuration;
installer reruns on Linux, macOS and Windows keep the explicit value. A macOS
`--force` reinstall resets it unless the variable is set in the installer's
environment. A change made only in Open WebUI's own Admin Settings is not a
persistent ODS configuration change.

This option passes full retrieved pages to the model instead of selecting embedded
chunks. It can use more context and include irrelevant text. Check the answer and
its citations, particularly with long pages or small-context models. The default
remains off, and document retrieval still needs its configured embedding provider.

---

## Installation Issues

### Docker Permission Denied

**Error:** `permission denied while trying to connect to the Docker daemon`

**Fix:**
```bash
# Add yourself to docker group
sudo usermod -aG docker $USER

# Log out and back in (or reboot)
# Verify with:
docker ps
```

### Pixel Cannot Access Docker

**Error:** `Pixel's Docker access check failed` during Docker setup, or
`Docker daemon is unavailable to the current user` in Pixel's bootstrap log.

Pixel runs Docker as the ODS install owner. The rest of the installer may be
able to use `sudo docker` even when that owner's Docker access fails. Current
Linux/WSL installers check the owner's access before downloading images and
show Docker's error in the terminal. This check also applies with `--skip-docker`;
that flag skips installing Docker, not Pixel's runtime requirements.

In a terminal as the owner named in the error, run:

```bash
docker info >/dev/null
```

Run it without `sudo`. It queries Docker without changing containers and keeps
the error visible while hiding the full info report. Use the reported error:

- **Permission denied:** for a system Docker Engine, check the owner's socket
  access and [Docker's Linux post-install instructions](https://docs.docker.com/engine/install/linux-postinstall/).
  Docker group membership grants root-level privileges; only grant it deliberately.
  If membership was just changed, open a new login session.
- **Cannot connect:** check that the intended daemon is running. On WSL, check
  Docker Desktop and its integration with the selected Ubuntu distribution.
- **Context, endpoint or TLS error:** check `docker context show`, `DOCKER_CONTEXT`,
  `DOCKER_HOST` and `DOCKER_CONFIG` in that user's session. Correct the setting
  identified by Docker rather than changing socket permissions.

Once the command succeeds, rerun the documented installer with the same install
directory and options. If you previously chose `--no-pixel`, replace it with
`--pixel` to add Pixel. This error alone does not call for `--force`, deleting
the ODS directory, or removing containers or volumes.

If the check succeeds but bootstrap still fails, it does not explain the earlier
failure. Keep the first error and `logs/pixel-install.log` from that attempt;
review them for credentials or private endpoints before sharing. Avoid repeated
reinstalls based only on the generic Docker message.

### NVIDIA Container Toolkit Missing

**Error:** `could not select device driver "" with capabilities: [[gpu]]`

**Fix:**
```bash
# Install NVIDIA Container Toolkit
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/$distribution/libnvidia-container.list | \
    sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
    sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

### AMD GPU Devices Missing in LXD/LXC

**Error:** installer reports missing `/dev/kfd`, `/dev/dri`, or `/dev/dri/renderD*`, or AMD services never become healthy inside an LXD container.

**Cause:** LXD/LXC containers can expose enough host CPU/sysfs information for ODS to recognize AMD/Strix Halo hardware while still hiding the actual GPU device nodes that Docker must mount into the AMD containers: `/dev/dri` for the default Vulkan llama.cpp image, and `/dev/kfd` as well for the ROCm image and ComfyUI.

**Fix for GPU acceleration:** pass the GPU devices from the LXD host into the container, then re-run the installer.

```bash
lxc config set <container> security.nesting=true
lxc config device add <container> gpu gpu
lxc config device add <container> kfd unix-char path=/dev/kfd
```

**CPU fallback:** if you do not need GPU acceleration inside the container, run:

```bash
GPU_BACKEND=cpu ./install.sh
```

Fresh installs now fall back to CPU mode automatically when AMD is auto-detected but the required device nodes are unavailable inside a container. If you explicitly force `GPU_BACKEND=amd`, the installer fails fast with passthrough guidance instead.

---

## Startup Issues

### llama-server Container Won't Start

Start in **Dashboard → Models** and check which runtime is selected. These
container commands apply to an ODS-managed Docker llama-server on Linux/WSL:

```bash
ods status
ods logs llama-server
```

Stop following logs with **Ctrl+C**. The `ods` CLI selects this installation's
Compose files; a bare `docker compose` command may select a different stack.

If inference runs natively on macOS or Windows, use the Models controls and the
[platform-specific model-management guidance](MODEL-MANAGEMENT.md#recommended-dashboard-models-page);
there may be no llama-server container. If **Models** reports an external or
remote API, inspect that provider and **Settings → Model connections** instead.
Restarting a local container does not repair the selected remote server.

Use the first reported error to choose the next step:

1. **Missing or incomplete model:** check free space with `df -h` and inspect
   download progress/error in **Models**. Resolve the reported disk, network or
   Hub-access problem, then retry **Download**. Wait for verification before
   choosing **Run**. Restarting inference does not complete a failed download.
2. **Insufficient memory:** follow [CUDA Out of Memory](#cuda-out-of-memory)
   below to select a suitable model/context through the managed controls.
3. **GPU unavailable:** run `ods doctor` and use the reported driver/device
   error. `nvidia-smi` is a driver check for NVIDIA hosts, not for AMD, Intel or
   Apple GPUs. See [Hardware Sizing](setup/HARDWARE-GUIDE.md) for supported hardware.

If Portal reports an interrupted model switch, use **Recover model switch** or,
from the Linux/WSL Bash CLI, `ods model recover`. Recovery reconciles the existing switch;
it does not download or choose another model. If it refuses, keep the saved
state and follow its reported repair guidance. See
[Interrupted switches](portal/PORTAL-MODEL-TRANSITIONS.md#interrupted-switches) before
attempting another activation; do not delete transaction journals to unlock it.

### Open WebUI Shows "No Models Available"

First inspect **Dashboard → Models**. A model may still be downloading/loading,
the selected runtime may have failed or stopped, or inference may be routed to
an external API. Follow the startup checks above for the runtime actually in use.

Wait while the download or runtime reports progress; loading time depends on the
model and hardware. Once Models reports the selected model running, send a short
message through Portal or an enabled chat app. If inference works there but
Open WebUI still has an empty list, inspect `ods logs open-webui` and its model
connection settings. See the [Open WebUI service guide](../extensions/services/open-webui/README.md).

### Port Already in Use

**Error:** `Bind for 0.0.0.0:3000 failed: port is already allocated`

**Fix:**
1. Find what's using the port:
   ```bash
   lsof -i :3000
   ```

2. Change port in `.env`:
   ```bash
   WEBUI_PORT=3100  # Example only: verify this port is free; 3001 is the dashboard
   ```

3. Restart:
   ```bash
   ods restart
   ```

---

## Runtime Issues

### CUDA Out of Memory

Identify the failing service in its logs first. ODS's managed local LLM can use llama.cpp or eligible NVIDIA vLLM; a `torch.cuda.OutOfMemoryError` from an image or speech extension
needs that extension's own memory settings. On an NVIDIA host, `nvidia-smi`
shows which processes use VRAM. On other backends, use their platform diagnostics.

For an ODS-managed local language model:

1. In **Models**, use **Configure context** on the running model and review the
   offered context sizes, memory estimates and compatibility warnings. Choose a
   smaller context only when it still meets the model's and enabled apps'
   requirements. A fixed 2K/4K context is not suitable for every Portal or Talk
   configuration.
2. If a suitable context does not fit, choose a smaller compatible model.
   **Download**, wait for verification, then **Run** it with the selected context.
   The managed activation updates the artifact, runtime and dependent app routes
   together. See [Model Management](MODEL-MANAGEMENT.md#recommended-dashboard-models-page).
3. For headless Linux/WSL maintenance, `ods model list` shows tier choices and marks
   downloaded artifacts. `ods model swap <tier>` activates an already-downloaded
   tier through the same host-agent transaction; it does not download a model or
   select an arbitrary GGUF file.

After activation, check the running model in **Models** and send a short message
through the affected chat app. Keep any reported activation or recovery error
visible; use the interrupted-switch guidance above if a switch remains pending.
For remote/external inference, change memory/context settings at the provider
that owns the model rather than editing this installation's local model fields.

### Responses Very Slow

**Possible causes:**

1. **Loading or warm-up:** Read actual runtime progress; no fixed delay is guaranteed.
2. **Memory pressure:** Check the selected model/context and competing workloads.
3. **Backend or remote route:** Verify actual device use or provider latency;
   NVIDIA diagnostics apply only to NVIDIA hardware.

### Whisper Not Transcribing

**Check:**
```bash
ods logs whisper
```

**Common fixes:**
1. Whisper may need to download model on first use — wait
2. Check that Whisper is running: `ods status`
3. Check the selected Whisper model/backend and available memory; requirements vary.

---

## Network Issues

### Can't Access WebUI Remotely

**By default, services bind to localhost only.**

Use the installer/network setting that controls `BIND_ADDRESS` and the supported
ODS lifecycle. Open WebUI sign-in and the initial administrator password must be
handled before exposing it. Dashboard network access uses authenticated port
3011; backend APIs remain local. Do not bypass these checks by editing a Compose
port mapping. See [network security](../SECURITY.md#quick-lan-access) and
[remote access](TAILSCALE.md). Docker-published ports can bypass ordinary host
firewall rules, so a blanket `ufw allow` is not the deployment boundary.

### Services Can't Communicate

**Check container network:**
```bash
docker network inspect ods-network
```

**Ensure all services use the same network** (default in our compose file).

---

## Data Issues

### Reset Everything

Uninstall is destructive and is not a model-switch recovery operation. Preserve
needed settings/data first and use the documented
[uninstall path](WINDOWS-QUICKSTART.md#uninstall-wsl-ods) on Windows/WSL or the
installed `ods-uninstall.sh` on Linux/macOS. Retention flags do not preserve
`.env` and generated configuration automatically.

### Backup Data

Use the installed `ods backup` workflow and read its scope in
[`ods-backup.sh`](../ods-backup.sh). A tar archive of a live `data/` directory is
not automatically a consistent backup of every service, Docker volume, host
runtime or credential store. Keep credentials and recovery material private.

### Restore Data

Use the matching `ods restore` workflow and
[`ods-restore.sh`](../ods-restore.sh). Review the archive and preservation limits,
stop active work as required, then verify service and model readiness. Do not
extract an arbitrary archive over a live installation as a generic repair.

---

## Extension runtime check (post-install)

After installation, phase 13 runs **manifest validation** and a **non-blocking** check of non-core services that have a compose fragment: it verifies whether each matching container exists, is running, and (when the manifest defines a health path and port) whether `http://127.0.0.1:<port><path>` responds.

**Run manually** from your install directory (e.g. `~/ods`):

```bash
bash scripts/extension-runtime-check.sh .
```

**Strict mode** (fails if any running service fails its health probe — useful in CI or scripted verification):

```bash
EXTENSION_RUNTIME_CHECK_STRICT=1 bash scripts/extension-runtime-check.sh .
```

If Docker is not running or not reachable, the script skips checks and exits successfully. Install **jq** and **curl** where possible so related tooling and health probes behave consistently.

If a service shows **running but health failed**, inspect logs and compose state:

```bash
cd ~/ods
ods status
ods logs <service>
```

---

## Getting Help

1. **Check logs:**
   ```bash
   ods logs <service>
   ```

2. **Check container status:**
   ```bash
   ods status
   ```

3. **Check GPU:**
   ```bash
   nvidia-smi
   ```

4. **Check disk:**
   ```bash
   df -h
   ```

5. **Open an issue:** https://github.com/Osmantic/ODS/issues

---

*Built by The Collective*
