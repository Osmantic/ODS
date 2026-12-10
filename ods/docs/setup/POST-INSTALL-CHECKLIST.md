# ODS — Post-Install Checklist

[Setup index](README.md) · [Documentation index](../README.md)

Run these checks after installation on Linux/macOS, or inside the installer's
Ubuntu distribution on Windows/WSL2. Check the enabled profile, not every optional
service. [Documentation index](../README.md) · [Support Matrix](../SUPPORT-MATRIX.md)

---

## 1. Overall health

```bash
ods status
```

Shows container status, service health checks, and GPU metrics in one view. All enabled services should report **healthy**. If any show as not responding, check the logs (step 6 below).

## 2. LLM response test

```bash
ods chat "Hello, are you working?"
```

You should receive a real text response; load time depends on the engine and model. If you see an error, check `ods logs llm`.

## 3. Web interface

Open the address printed by the installer. Eligible hosts use Portal at
`http://localhost:3001/pixel`; Open WebUI is at `http://localhost:3000` only when
enabled. Send a real message through the selected interface.

For Portal, ask it to check ODS status and confirm it uses `pixel_ods_status`
without exposing credentials or internal paths. On qualified Linux/WSL2 systemd
hosts, also check the private path:

```bash
systemctl is-active openclaw-gateway.service pixel-ingress.service
curl --unix-socket /run/ods-pixel/pixel-ingress.sock http://localhost/health
docker inspect --format '{{.State.Health.Status}}' ods-pixel-edge
```

Expected results are two `active` lines, `{"status":"ok"}`, and `healthy`.
macOS uses native managed services, not these systemd commands. See
[Pixel](../PIXEL.md) and [macOS Quickstart](../MACOS-QUICKSTART.md) for that path.

## 4. GPU verification

**NVIDIA** — GPU utilisation, VRAM, and temperature appear automatically in `ods status`.

**AMD:**
```bash
ods gpu status
```

**Apple Silicon** — inspect native llama-server startup logs and the Dashboard
after a real completion. Confirm the selected Metal runtime is responding;
container health alone does not prove native inference.

## 5. Check enabled services

```bash
ods list
```

Dashboard, Dashboard API and the configured model gateway should be available.
The model may run in llama-server, managed vLLM or a native/external process;
Open WebUI may be absent when Portal is selected. Optional services should match
your saved choices. A deliberately replaced llama-server container is not a failure.

## 6. Diagnose a failing service

```bash
ods logs <service>     # e.g. ods logs llm
```

Replace `<service>` with the name from `ods list`. Common aliases: `llm` for llama-server, `stt` for Whisper, `tts` for Kokoro.

---

If a service fails its health check after reviewing logs, see [TROUBLESHOOTING.md](../TROUBLESHOOTING.md).
