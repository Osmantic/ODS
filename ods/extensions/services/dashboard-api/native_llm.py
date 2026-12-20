"""Direct native llama-server client, document extractor, and workspace tool for Windows Desktop."""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import logging
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Optional
from urllib.parse import urlparse

import httpx

import config
from context_budget import (
    BudgetedContext,
    DEFAULT_CONTEXT_WINDOW,
    budget_tool_loop_messages,
    estimate_text_tokens,
    plan_context_budget,
)
from gpu import get_gpu_info, read_windows_user_gpu_preference

logger = logging.getLogger(__name__)

DEFAULT_NATIVE_SYSTEM_PROMPT = (
    "You are ODS, the resident AI assistant on this Windows ODS installation. "
    "You have access to a sandboxed workspace and a live preview environment in Portal.\n\n"
    "## Workspace Tools & Capabilities\n"
    "You have native tools to interact directly with the workspace:\n"
    "- write: Create or overwrite a file in the workspace. Parameters: path (string), content (string).\n"
    "- read: Read a file from the workspace. Parameters: path (string).\n"
    "- edit: Edit an existing file by replacing oldText with newText. Parameters: path (string), oldText (string), newText (string).\n"
    "- pixel_ods_workspace_preview: Declare or update preview settings for a workspace project directory. Parameters: relativeDirectory (string).\n\n"
    "## Instructions\n"
    "1. USE TOOLS DIRECTLY: Whenever the user asks you to create, code, modify, rewrite, or update files, execute the corresponding tool call (e.g. `write`).\n"
    "2. DO NOT DUMP RAW CODE IN CHAT: Never dump long code blocks or file implementations directly into chat messages. The implementation belongs inside the workspace file via the `write` tool.\n"
    "3. WEB APPS & PROJECTS: When creating a web project or interactive tool, include an `index.html` file in the project folder so Portal Workspace can immediately render and preview it.\n"
    "4. WORKSPACE CONFIRMATION: Once your tool calls are complete, provide a concise conversational summary confirming what you created or updated."
)

WORKSPACE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write",
            "description": "Create or overwrite a file in the workspace.",
            "parameters": {
                "type": "object",
                "required": ["path", "content"],
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the workspace file to write."},
                    "content": {"type": "string", "description": "Complete UTF-8 file content."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read",
            "description": "Read the contents of a file in the workspace.",
            "parameters": {
                "type": "object",
                "required": ["path"],
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the workspace file to read."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit",
            "description": "Edit an existing file by replacing oldText with newText.",
            "parameters": {
                "type": "object",
                "required": ["path", "oldText", "newText"],
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the workspace file to edit."},
                    "oldText": {"type": "string", "description": "Exact text to find and replace."},
                    "newText": {"type": "string", "description": "Replacement text."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pixel_ods_workspace_preview",
            "description": "Configure or declare the active workspace preview relative directory.",
            "parameters": {
                "type": "object",
                "required": ["relativeDirectory"],
                "properties": {
                    "relativeDirectory": {
                        "type": "string",
                        "description": "Relative directory in the workspace to preview, e.g. 'playground/parallel-ods'.",
                    },
                },
            },
        },
    },
]

MAX_CONVERSATIONS = 200
MAX_CONVERSATION_STORE_BYTES = 16 * 1024 * 1024
MAX_WORKSPACE_FILE_BYTES = 4 * 1024 * 1024
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_CHARS = 80_000

_SAFE_RELATIVE_PATH = re.compile(r"^[A-Za-z0-9_.\-/]{1,180}$")
_WRITE_FILE_BLOCK_RE = re.compile(
    r'<ods_write_file\s+path="([^"\r\n]{1,180})"\s*>\r?\n?(.*?)</ods_write_file>',
    re.DOTALL,
)
_MARKDOWN_CODE_FILE_RE = re.compile(
    r'```(?:[a-zA-Z0-9_-]+)?(?:\s+(?:filename=)?["\']?([A-Za-z0-9_.\-/]{1,180}\.[a-zA-Z0-9]{1,10})["\']?)\r?\n(.*?)```',
    re.DOTALL,
)

TEXT_EXTENSIONS = frozenset(
    {
        ".txt",
        ".md",
        ".markdown",
        ".csv",
        ".tsv",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
        ".log",
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".html",
        ".css",
        ".ps1",
        ".sh",
        ".bat",
        ".cmd",
        ".c",
        ".cpp",
        ".h",
        ".hpp",
        ".cs",
        ".rs",
        ".go",
        ".java",
        ".sql",
        ".xml",
    }
)


def resolve_native_llm_endpoint() -> str:
    """Return the validated loopback URL for the native llama-server process."""
    llama_port = (
        os.environ.get("LLAMA_PORT", "").strip()
        or config.read_live_env_value("LLAMA_PORT").strip()
        or "8085"
    )
    default_url = f"http://127.0.0.1:{llama_port}" if llama_port.isdigit() else "http://127.0.0.1:8085"
    raw = (
        os.environ.get("ODS_NATIVE_LLM_URL", "").strip()
        or config.read_live_env_value("ODS_NATIVE_LLM_URL").strip()
        or os.environ.get("ODS_LLAMA_ENDPOINT", "").strip()
        or config.read_live_env_value("ODS_LLAMA_ENDPOINT").strip()
        or default_url
    )
    parsed = urlparse(raw)
    if parsed.scheme != "http":
        raise ValueError(f"ODS_NATIVE_LLM_URL must use http:// loopback, got {raw!r}")
    host = (parsed.hostname or "").strip().lower()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError(f"ODS_NATIVE_LLM_URL must target loopback, got {raw!r}")
    norm_host = "127.0.0.1" if host == "localhost" else host
    port = parsed.port or 8085
    if norm_host == "::1":
        return f"http://[::1]:{port}"
    return f"http://{norm_host}:{port}"


def resolve_native_llm_api_key() -> str:
    """Resolve the owner API key used to authenticate against native llama-server."""
    for env_key in ("ODS_NATIVE_LLM_API_KEY", "LLAMA_SERVER_API_KEY"):
        val = os.environ.get(env_key, "").strip() or config.read_live_env_value(env_key).strip()
        if val:
            return val

    candidate_paths: list[Path] = []
    if config.DATA_DIR:
        candidate_paths.append(Path(config.DATA_DIR) / "native-runtime" / "api-key")
        candidate_paths.append(Path(config.DATA_DIR) / "portal-runtime" / "api-key")

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        base = Path(local_app_data) / "ODS"
        candidate_paths.append(base / "portal-runtime" / "api-key")
        candidate_paths.append(base / "native-runtime" / "api-key")

    for path in candidate_paths:
        try:
            if path.is_file():
                key = path.read_text(encoding="utf-8").strip()
                if key:
                    return key
        except OSError:
            continue
    return ""


def _native_llm_headers() -> dict[str, str]:
    headers = {"Accept": "application/json"}
    api_key = resolve_native_llm_api_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def get_native_models_directories() -> list[Path]:
    """Return candidate directories where local .gguf models are stored."""
    dirs: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        norm = str(p).replace("/", "\\").lower()
        if norm not in seen:
            seen.add(norm)
            dirs.append(p)

    env_models_dir = os.environ.get("ODS_MODELS_DIR", "").strip()
    if env_models_dir:
        _add(Path(env_models_dir))
    if config.DATA_DIR:
        _add(Path(config.DATA_DIR) / "models")
    if config.INSTALL_DIR:
        _add(Path(config.INSTALL_DIR) / "models")
        _add(Path(config.INSTALL_DIR) / "data" / "models")
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        _add(Path(local_app_data) / "ODS" / "models")
    return dirs


def list_local_gguf_models() -> list[dict[str, Any]]:
    """List verified/present .gguf model files across native model directories."""
    models: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for directory in get_native_models_directories():
        if not directory.is_dir():
            continue
        try:
            for item in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
                if not item.is_file() or not item.name.lower().endswith(".gguf"):
                    continue
                if item.name.lower().startswith("mmproj"):
                    continue
                key = item.name.lower()
                if key in seen_names:
                    continue
                seen_names.add(key)
                stat = item.stat()
                stamp_path = Path(f"{item}.sha256.json")
                sha256 = None
                verified = False
                if stamp_path.is_file():
                    try:
                        stamp = json.loads(stamp_path.read_text(encoding="utf-8"))
                        if int(stamp.get("size", -1)) == stat.st_size:
                            sha256 = stamp.get("sha256")
                            verified = bool(sha256)
                    except (OSError, ValueError, TypeError):
                        pass
                models.append(
                    {
                        "id": item.name,
                        "filename": item.name,
                        "path": str(item),
                        "sizeBytes": stat.st_size,
                        "sizeGB": round(stat.st_size / (1024**3), 2),
                        "sha256": sha256,
                        "verified": verified,
                    }
                )
        except OSError:
            continue
    return models


async def get_native_llm_status() -> dict[str, Any]:
    """Probe the native llama-server process and return unified status."""
    endpoint = resolve_native_llm_endpoint()
    headers = _native_llm_headers()
    timeout = httpx.Timeout(connect=0.5, read=1.5, write=1.5, pool=1.5)

    healthy = False
    loaded_model: str | None = None
    context_length = DEFAULT_CONTEXT_WINDOW
    vision_supported = False
    detail = "Native llama-server is not reachable"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            health_resp = await client.get(f"{endpoint}/health", headers=headers)
            if health_resp.status_code == 200:
                healthy = True
                models_resp, props_resp = await asyncio.gather(
                    client.get(f"{endpoint}/v1/models", headers=headers),
                    client.get(f"{endpoint}/props", headers=headers),
                    return_exceptions=True,
                )
                if isinstance(models_resp, httpx.Response) and models_resp.status_code == 200:
                    data = models_resp.json().get("data", [])
                    if isinstance(data, list) and data and isinstance(data[0], dict):
                        loaded_model = str(data[0].get("id") or "").strip() or None
                if isinstance(props_resp, httpx.Response) and props_resp.status_code == 200:
                    props = props_resp.json()
                    if isinstance(props, dict):
                        default_gen = props.get("default_generation_settings")
                        if isinstance(default_gen, dict) and isinstance(default_gen.get("n_ctx"), int):
                            context_length = max(512, int(default_gen["n_ctx"]))
                        elif isinstance(props.get("n_ctx"), int):
                            context_length = max(512, int(props["n_ctx"]))
                        if not loaded_model and isinstance(props.get("model_alias"), str):
                            loaded_model = props["model_alias"].strip() or None
                        elif not loaded_model and isinstance(props.get("model_path"), str):
                            loaded_model = Path(props["model_path"]).name or None
                        modalities = props.get("modalities")
                        if isinstance(modalities, dict) and modalities.get("vision") is True:
                            vision_supported = True
                        elif bool(props.get("clip_model_path") or props.get("mmproj")):
                            vision_supported = True
                detail = (
                    f"Ready on {loaded_model} ({context_length} ctx)"
                    if loaded_model
                    else "Native llama-server is healthy"
                )
            elif health_resp.status_code == 503:
                detail = "Native llama-server is loading the model..."
    except (httpx.HTTPError, OSError, ValueError):
        healthy = False

    if not loaded_model:
        env_model = (
            os.environ.get("GGUF_FILE", "").strip()
            or config.read_live_env_value("GGUF_FILE").strip()
            or os.environ.get("LLM_MODEL", "").strip()
            or config.read_live_env_value("LLM_MODEL").strip()
        )
        if env_model and healthy:
            loaded_model = env_model

    gpu_pref = read_windows_user_gpu_preference()
    gpu_info = get_gpu_info()
    gpu_summary = None
    if gpu_info:
        gpu_summary = {
            "name": gpu_info.name,
            "backend": gpu_info.gpu_backend,
            "vramTotalMB": gpu_info.memory_total_mb,
            "vramUsedMB": gpu_info.memory_used_mb if gpu_info.memory_usage_available else None,
            "utilizationPercent": gpu_info.utilization_percent if gpu_info.utilization_available else None,
            "temperatureC": gpu_info.temperature_c if gpu_info.temperature_available else None,
            "powerW": gpu_info.power_w,
        }

    return {
        "available": healthy and bool(loaded_model),
        "healthy": healthy,
        "status": "ready" if (healthy and loaded_model) else ("loading" if healthy else "offline"),
        "model": loaded_model,
        "contextLength": context_length,
        "visionSupported": vision_supported,
        "endpoint": endpoint,
        "detail": detail,
        "gpuPreference": gpu_pref,
        "gpu": gpu_summary,
        "localModels": list_local_gguf_models(),
    }


def find_llama_server_binary() -> Path | None:
    """Locate the native llama-server executable on Windows."""
    env_bin = (
        os.environ.get("LLAMA_SERVER_BIN", "").strip()
        or os.environ.get("ODS_LLAMA_SERVER_PATH", "").strip()
        or config.read_live_env_value("LLAMA_SERVER_BIN").strip()
    )
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return p

    which_bin = shutil.which("llama-server.exe") or shutil.which("llama-server")
    if which_bin:
        p = Path(which_bin)
        if p.is_file():
            return p

    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        candidates.append(Path(local_app_data) / "ODS" / "runtimes" / "llama" / "llama-server.exe")
    if config.INSTALL_DIR:
        candidates.extend([
            Path(config.INSTALL_DIR) / "runtimes" / "llama" / "llama-server.exe",
            Path(config.INSTALL_DIR) / "llama-server" / "llama-server.exe",
            Path(config.INSTALL_DIR) / "llama-server.exe",
        ])
    if config.DATA_DIR:
        candidates.append(Path(config.DATA_DIR).parent / "runtimes" / "llama" / "llama-server.exe")

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return None


_MANAGED_LLAMA_PID: Optional[int] = None
_LAST_EFFECTIVE_LLAMA_CTX: Optional[int] = None


def clear_last_effective_llama_context() -> None:
    """Clear the last recorded effective llama-server context length."""
    global _LAST_EFFECTIVE_LLAMA_CTX
    _LAST_EFFECTIVE_LLAMA_CTX = None


def get_last_effective_llama_context() -> Optional[int]:
    """Return the effective context length from the last healthy llama-server launch."""
    return _LAST_EFFECTIVE_LLAMA_CTX


def _get_managed_llama_pid_file() -> Optional[Path]:
    for base in (config.DATA_DIR, config.INSTALL_DIR):
        if base:
            return Path(base) / ".llama-server.pid"
    home = Path.home() / "ods"
    return home / ".llama-server.pid"


def _read_managed_llama_pid() -> Optional[int]:
    global _MANAGED_LLAMA_PID
    if isinstance(_MANAGED_LLAMA_PID, int) and _MANAGED_LLAMA_PID > 0:
        return _MANAGED_LLAMA_PID
    pid_file = _get_managed_llama_pid_file()
    if pid_file and pid_file.is_file():
        try:
            val = pid_file.read_text(encoding="utf-8").strip()
            if val.isdigit():
                _MANAGED_LLAMA_PID = int(val)
                return _MANAGED_LLAMA_PID
        except OSError:
            pass
    return None


def _save_managed_llama_pid(pid: int) -> None:
    global _MANAGED_LLAMA_PID
    _MANAGED_LLAMA_PID = pid
    pid_file = _get_managed_llama_pid_file()
    if pid_file:
        try:
            pid_file.parent.mkdir(parents=True, exist_ok=True)
            pid_file.write_text(str(pid), encoding="utf-8")
        except OSError as exc:
            logger.debug("Failed saving managed llama PID file: %s", exc)


def _clear_managed_llama_pid() -> None:
    global _MANAGED_LLAMA_PID
    _MANAGED_LLAMA_PID = None
    pid_file = _get_managed_llama_pid_file()
    if pid_file and pid_file.is_file():
        try:
            pid_file.unlink()
        except OSError:
            pass


def _verify_managed_process_executable(pid: int, expected_bin: Optional[Path] = None) -> bool:
    """Verify that PID corresponds to our managed llama-server executable."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            res = subprocess.run(
                ["tasklist.exe", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode != 0 or not res.stdout.strip():
                return False
            first_line = res.stdout.strip().splitlines()[0]
            if "llama-server" not in first_line.lower():
                return False
            if expected_bin is None or not expected_bin.exists():
                return False

            expected_norm = os.path.normcase(str(expected_bin.resolve()))
            try:
                pwsh_res = subprocess.run(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').ExecutablePath",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if pwsh_res.returncode == 0 and pwsh_res.stdout and pwsh_res.stdout.strip():
                    raw_exe = pwsh_res.stdout.strip().splitlines()[0].strip()
                    if raw_exe:
                        return os.path.normcase(str(Path(raw_exe).resolve())) == expected_norm
            except Exception as pwsh_exc:
                logger.debug("PowerShell CIM executable query failed for PID %d: %s", pid, pwsh_exc)

            try:
                wmic_res = subprocess.run(
                    ["wmic.exe", "process", "where", f"ProcessId={pid}", "get", "ExecutablePath", "/format:value"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if wmic_res.returncode == 0 and wmic_res.stdout:
                    for line in wmic_res.stdout.splitlines():
                        if line.strip().startswith("ExecutablePath="):
                            raw_exe = line.split("=", 1)[1].strip()
                            if raw_exe:
                                return os.path.normcase(str(Path(raw_exe).resolve())) == expected_norm
            except Exception as wmic_exc:
                logger.debug("wmic executable query failed for PID %d: %s", pid, wmic_exc)

            # Fail closed when executable ownership cannot be verified
            return False
        except Exception as exc:
            logger.debug("Process verification failed for PID %d: %s", pid, exc)
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


def stop_managed_native_llama_server(expected_bin: Optional[Path] = None) -> None:
    """Terminate only the ODS-managed llama-server PID, preserving foreign servers."""
    pid = _read_managed_llama_pid()
    if not pid:
        return
    target_bin = expected_bin or find_llama_server_binary()
    if _verify_managed_process_executable(pid, target_bin):
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill.exe", "/F", "/PID", str(pid)],
                    capture_output=True,
                    timeout=10,
                )
            else:
                os.kill(pid, signal.SIGTERM)
        except Exception as exc:
            logger.warning("Failed terminating managed llama-server PID %s: %s", pid, exc)
    _clear_managed_llama_pid()


def restart_native_llama_server(
    model_path: str | Path,
    context_length: int = 4096,
    alias: str = "",
    timeout_seconds: float = 60.0,
) -> bool:
    """Terminate any existing llama-server process and launch it with the specified model."""
    global _LAST_EFFECTIVE_LLAMA_CTX
    _LAST_EFFECTIVE_LLAMA_CTX = None
    bin_path = find_llama_server_binary()
    if bin_path is None:
        logger.error("Cannot restart native llama-server: binary not found")
        return False

    target_model = Path(model_path).resolve()
    if not target_model.is_file():
        logger.error("Cannot restart native llama-server: model file not found: %s", target_model)
        return False

    llama_port = (
        os.environ.get("LLAMA_PORT", "").strip()
        or config.read_live_env_value("LLAMA_PORT").strip()
        or "8085"
    )
    port_num = int(llama_port) if llama_port.isdigit() else 8085
    host = "127.0.0.1"

    stop_managed_native_llama_server(bin_path)

    for _ in range(25):
        try:
            with socket.create_connection((host, port_num), timeout=0.2):
                time.sleep(0.2)
        except (OSError, ConnectionRefusedError):
            break

    gpu_pref = read_windows_user_gpu_preference()
    pref_mode = gpu_pref.get("mode") if isinstance(gpu_pref, dict) else str(gpu_pref)
    if pref_mode == "power_saving":
        gpu_args = ["-ngl", "0", "--device", "none"]
    else:
        gpu_args = ["-ngl", "99"]

    ctx = int(context_length) if context_length and int(context_length) > 0 else 4096

    cmd = [
        str(bin_path),
        "-m",
        str(target_model),
        "--host",
        host,
        "--port",
        str(port_num),
        "-c",
        str(ctx),
        "--parallel",
        "1",
        "--fit",
        "off",
    ] + gpu_args

    if alias:
        cmd.extend(["--alias", str(alias)])

    parent = target_model.parent
    mmproj_candidates = [
        parent / f"{target_model.stem}.mmproj.gguf",
        parent / f"{target_model.stem}-mmproj.gguf",
    ] + list(parent.glob("*mmproj*.gguf"))
    for mm in mmproj_candidates:
        if mm.is_file():
            cmd.extend(["--mmproj", str(mm)])
            break

    creationflags = 0x08000000 if sys.platform == "win32" else 0
    logger.info("Starting native llama-server: %s", " ".join(cmd))
    try:
        proc = subprocess.Popen(
            cmd,
            creationflags=creationflags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        _save_managed_llama_pid(proc.pid)
    except Exception as exc:
        logger.exception("Failed to spawn native llama-server: %s", exc)
        return False

    deadline = time.monotonic() + timeout_seconds
    health_url = f"http://{host}:{port_num}/health"
    headers = _native_llm_headers()

    while time.monotonic() < deadline:
        poll_res = proc.poll()
        if isinstance(poll_res, int):
            logger.warning(
                "Native llama-server process exited prematurely with code %s (ctx=%d)",
                poll_res,
                ctx,
            )
            if ctx > 4096:
                logger.info("Retrying native llama-server with safe baseline context 4096...")
                fallback_ok = restart_native_llama_server(
                    model_path=target_model,
                    context_length=4096,
                    alias=alias,
                    timeout_seconds=timeout_seconds,
                )
                if fallback_ok:
                    # Sync .env CTX_SIZE to 4096 only after the fallback retry proves healthy
                    seen_env_paths: set[Path] = set()
                    try:
                        for base_dir in (config.INSTALL_DIR, config.DATA_DIR):
                            if not base_dir:
                                continue
                            env_f = (Path(base_dir) / ".env").resolve()
                            if env_f in seen_env_paths or not env_f.is_file():
                                continue
                            seen_env_paths.add(env_f)
                            lines = []
                            for line in env_f.read_text(encoding="utf-8").splitlines():
                                if line.strip().startswith("CTX_SIZE="):
                                    lines.append("CTX_SIZE=4096")
                                else:
                                    lines.append(line)
                            env_f.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    except Exception as env_exc:
                        logger.debug("Failed updating CTX_SIZE in .env: %s", env_exc)
                return fallback_ok
            return False

        try:
            with httpx.Client(timeout=1.0) as client:
                res = client.get(health_url, headers=headers)
                if res.status_code == 200:
                    _LAST_EFFECTIVE_LLAMA_CTX = ctx
                    logger.info("Native llama-server successfully started and healthy with %s (ctx=%d)", target_model.name, ctx)
                    return True
        except Exception:
            pass
        time.sleep(0.5)

    logger.error("Timed out waiting for native llama-server to become healthy on port %d", port_num)
    _LAST_EFFECTIVE_LLAMA_CTX = None
    return False


# ============================================================================
# Document & PDF Text Extraction
# ============================================================================


def _extract_pdf_text_bytes(raw_bytes: bytes) -> str:
    """Extract readable text from a PDF file using pypdf (if available) or built-in stream parser."""
    try:
        import pypdf  # type: ignore
        import io

        reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        joined = "\n\n".join(p.strip() for p in pages if p.strip())
        if joined:
            return joined
    except Exception:
        pass

    # Pure-Python fallback for standard PDF text objects (BT ... ET / Tj / TJ)
    # including FlateDecode compressed content streams.
    chunks: list[str] = []

    def _collect_text_ops(stream_text: str) -> None:
        for bt_block in re.findall(r"BT\b(.*?)ET\b", stream_text, flags=re.DOTALL):
            for literal in re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", bt_block):
                cleaned = (
                    literal.replace(r"\(", "(")
                    .replace(r"\)", ")")
                    .replace(r"\n", "\n")
                    .replace(r"\r", "\r")
                    .replace(r"\t", "\t")
                    .replace(r"\\", "\\")
                )
                if cleaned.strip():
                    chunks.append(cleaned)
            for array_body in re.findall(r"\[(.*?)\]\s*TJ", bt_block, flags=re.DOTALL):
                parts = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", array_body)
                if parts:
                    line = "".join(
                        p.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
                        for p in parts
                    )
                    if line.strip():
                        chunks.append(line)

    # 1. Inspect uncompressed text blocks
    _collect_text_ops(raw_bytes.decode("latin-1", errors="ignore"))

    # 2. Decompress FlateDecode streams
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw_bytes, flags=re.DOTALL):
        stream_data = match.group(1)
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decompressed = zlib.decompress(stream_data, wbits)
                _collect_text_ops(decompressed.decode("latin-1", errors="ignore"))
                break
            except Exception:
                continue

    return "\n".join(chunks).strip()


def extract_document_text(filename: str, raw_bytes: bytes, content_type: str = "") -> dict[str, Any]:
    """Extract bounded UTF-8 text from an uploaded document, code file, or PDF."""
    safe_name = Path(filename or "document.txt").name
    ext = Path(safe_name).suffix.lower()
    mime = (content_type or "").split(";", 1)[0].strip().lower()

    if len(raw_bytes) > MAX_DOCUMENT_BYTES:
        raise ValueError(f"Document {safe_name!r} exceeds the {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB limit")

    if ext == ".pdf" or mime == "application/pdf":
        text = _extract_pdf_text_bytes(raw_bytes)
        if not text:
            raise ValueError(f"Could not extract readable text from PDF {safe_name!r}")
    elif ext in TEXT_EXTENSIONS or mime.startswith("text/") or mime in {"application/json", "application/xml"}:
        if b"\x00" in raw_bytes[:4096]:
            raise ValueError(f"File {safe_name!r} appears to be a binary file, not UTF-8 text")
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported document format for {safe_name!r} ({mime or ext})")

    truncated = False
    if len(text) > MAX_DOCUMENT_CHARS:
        text = text[:MAX_DOCUMENT_CHARS] + "\n\n[... document truncated ...]"
        truncated = True

    return {
        "filename": safe_name,
        "characters": len(text),
        "truncated": truncated,
        "text": text,
    }


# ============================================================================
# Local Workspace File Tool
# ============================================================================


def get_workspace_root() -> Path:
    """Return the sandboxed workspace directory for files created by local chat.

    Prioritizes ODS_WORKSPACE_DIR, then DATA_DIR / workspace, then INSTALL_DIR / data / workspace,
    falling back to ~/ods/data/workspace.
    """
    env_ws = os.environ.get("ODS_WORKSPACE_DIR", "").strip()
    if env_ws:
        root = Path(env_ws)
        root.mkdir(parents=True, exist_ok=True)
        return root.resolve()

    data_dir = getattr(config, "DATA_DIR", None) or os.environ.get("ODS_DATA_DIR", "").strip()
    if data_dir:
        base = Path(data_dir)
    else:
        install_dir = getattr(config, "INSTALL_DIR", None) or os.environ.get("ODS_INSTALL_DIR", "").strip()
        if install_dir:
            base = Path(install_dir) / "data"
        else:
            base = Path.home() / "ods" / "data"
    root = base / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _resolve_workspace_file_target(relative_path: str) -> tuple[str, Path]:
    """Validate relative_path and return (normalized_path, resolved_target) inside workspace_root."""
    cleaned = (relative_path or "").strip().replace("\\", "/").lstrip("/")
    segments = cleaned.split("/")
    if (
        not cleaned
        or "\x00" in cleaned
        or ":" in cleaned
        or not _SAFE_RELATIVE_PATH.fullmatch(cleaned)
        or any(seg in ("", ".", "..", ".ods_snapshots") or seg.startswith(".") for seg in segments)
    ):
        raise ValueError(f"Unsafe workspace file path: {relative_path!r}")

    root = get_workspace_root()
    target = (root / cleaned).resolve()
    snapshots_root = (root / ".ods_snapshots").resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Workspace path escapes root: {relative_path!r}") from exc
    if target.is_relative_to(snapshots_root):
        raise ValueError(f"Unsafe workspace file path: {relative_path!r}")
    return cleaned, target


def write_workspace_file(relative_path: str, content: str) -> dict[str, Any]:
    """Write a UTF-8 file inside the sandboxed workspace directory."""
    cleaned, target = _resolve_workspace_file_target(relative_path)

    encoded = content.encode("utf-8")
    if len(encoded) > MAX_WORKSPACE_FILE_BYTES:
        raise ValueError(f"Workspace file {cleaned!r} exceeds size limit")

    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path = target.with_name(f".{target.name}.tmp-{os.getpid()}")
    try:
        temp_path.write_bytes(encoded)
        temp_path.replace(target)
    except Exception:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    sha256 = hashlib.sha256(encoded).hexdigest()
    return {
        "path": cleaned,
        "sizeBytes": len(encoded),
        "sha256": sha256,
        "downloadUrl": f"/api/local-chat/workspace/files/{cleaned}",
    }


def read_workspace_file(relative_path: str) -> dict[str, Any]:
    """Read a UTF-8 file inside the sandboxed workspace directory."""
    cleaned, target = _resolve_workspace_file_target(relative_path)

    if not target.is_file():
        raise FileNotFoundError(f"File not found in workspace: {cleaned}")

    file_size = target.stat().st_size
    if file_size > MAX_WORKSPACE_FILE_BYTES:
        raise ValueError(f"Workspace file {cleaned!r} exceeds size limit")

    content = target.read_text(encoding="utf-8", errors="replace")
    return {
        "path": cleaned,
        "content": content,
        "sizeBytes": file_size,
    }


def edit_workspace_file(relative_path: str, old_text: str, new_text: str) -> dict[str, Any]:
    """Edit an existing workspace file by replacing old_text with new_text."""
    data = read_workspace_file(relative_path)
    content = data["content"]
    if old_text not in content:
        raise ValueError(f"Target text to replace was not found in {relative_path!r}")

    updated = content.replace(old_text, new_text, 1)
    return write_workspace_file(relative_path, updated)


def execute_workspace_file_blocks(reply_text: str, user_prompt: str = "") -> list[dict[str, Any]]:
    """Parse and execute any <ods_write_file path="..."> or markdown annotated file blocks in reply_text."""
    delivered: list[dict[str, Any]] = []
    if not reply_text:
        return delivered

    written_paths: set[str] = set()

    # 1. Structured <ods_write_file path="..."> tags (closed or unclosed at EOF)
    write_block_pattern = re.compile(
        r'<ods_write_file\s+path="([^"\r\n]{1,180})"\s*>\r?\n?(.*?)(?:</ods_write_file>|\Z)',
        re.DOTALL,
    )
    if "<ods_write_file" in reply_text:
        for match in write_block_pattern.finditer(reply_text):
            rel_path, body = match.group(1).strip(), match.group(2)
            if not body.strip():
                continue
            try:
                record = write_workspace_file(rel_path, body)
                delivered.append(record)
                written_paths.add(record["path"])
            except ValueError as exc:
                logger.warning("Refused workspace file write %r: %s", rel_path, exc)

    # 2. JSON tool call format: <tool_call>{"name":"write_file","arguments":{"path":"...","content":"..."}}</tool_call>
    tool_call_pattern = re.compile(
        r'<tool_call>\s*(\{.*?\})\s*</tool_call>',
        re.DOTALL,
    )
    for match in tool_call_pattern.finditer(reply_text):
        try:
            tc = json.loads(match.group(1))
            if isinstance(tc, dict) and tc.get("name") in ("write_file", "write_workspace_file", "create_file"):
                args = tc.get("arguments") or tc.get("parameters") or {}
                rel_path = str(args.get("path") or args.get("filename") or args.get("relative_path") or "").strip()
                body = str(args.get("content") or args.get("body") or "")
                if rel_path and body and rel_path not in written_paths:
                    record = write_workspace_file(rel_path, body)
                    delivered.append(record)
                    written_paths.add(record["path"])
        except Exception:
            pass

    # 3. Markdown annotated code blocks (```lang filename.ext or ```lang filename="filename.ext")
    markdown_code_pattern = re.compile(
        r'```(?:[a-zA-Z0-9_-]+)?(?:\s+(?:filename=)?["\']?([A-Za-z0-9_.\-/]{1,180}\.[a-zA-Z0-9]{1,10})["\']?)\r?\n(.*?)(?:```|\Z)',
        re.DOTALL,
    )
    for match in markdown_code_pattern.finditer(reply_text):
        rel_path, body = match.group(1).strip(), match.group(2)
        if rel_path in written_paths or not body.strip():
            continue
        try:
            record = write_workspace_file(rel_path, body)
            delivered.append(record)
            written_paths.add(record["path"])
        except ValueError as exc:
            logger.warning("Refused workspace markdown file write %r: %s", rel_path, exc)

    # 4. Code block where the first line is a file path comment (e.g. // playground/parallel-ods/storage.js or # main.py)
    first_line_comment_pattern = re.compile(
        r'```(?:[a-zA-Z0-9_-]+)?\r?\n'
        r'(?:\s*(?://|#|/\*|<!--)\s*([A-Za-z0-9_.\-/]{1,180}\.[a-zA-Z0-9]{1,10})(?:\s*\*/|\s*-->)?\s*)\r?\n'
        r'(.*?)(?:```|\Z)',
        re.DOTALL,
    )
    for match in first_line_comment_pattern.finditer(reply_text):
        rel_path, body = match.group(1).strip(), match.group(2)
        if rel_path in written_paths or not body.strip():
            continue
        try:
            record = write_workspace_file(rel_path, body)
            delivered.append(record)
            written_paths.add(record["path"])
        except ValueError as exc:
            logger.warning("Refused workspace comment-header file write %r: %s", rel_path, exc)

    # 5. Code block preceded by filename header (e.g. ### index.html or `index.html`:)
    header_re = re.compile(
        r'(?:^|\n)(?:###?\s*|\*\*)?([A-Za-z0-9_.\-/]{1,180}\.[a-zA-Z0-9]{1,10})(?:\*\*)?\s*:\s*\r?\n```(?:[a-zA-Z0-9_-]+)?\r?\n(.*?)(?:```|\Z)',
        re.DOTALL,
    )
    for match in header_re.finditer(reply_text):
        rel_path, body = match.group(1).strip(), match.group(2)
        if rel_path in written_paths or not body.strip():
            continue
        try:
            record = write_workspace_file(rel_path, body)
            delivered.append(record)
            written_paths.add(record["path"])
        except ValueError as exc:
            logger.warning("Refused workspace header file write %r: %s", rel_path, exc)

    # 6. Standard HTML block containing <!DOCTYPE html> or <html
    if "index.html" not in written_paths:
        generic_html_re = re.compile(
            r'```(?:html)?\r?\n(<!DOCTYPE\s+html.*?)(?:```|\Z)',
            re.DOTALL | re.IGNORECASE,
        )
        for match in generic_html_re.finditer(reply_text):
            body = match.group(1)
            if not body.strip():
                continue
            try:
                record = write_workspace_file("index.html", body)
                delivered.append(record)
                written_paths.add("index.html")
                break
            except ValueError as exc:
                logger.warning("Refused workspace html file write: %s", exc)

    # 7. Fallback: single code block matching explicit candidate path requested in user prompt
    if not delivered and user_prompt:
        user_path_match = re.search(
            r'\b(?:create|write|modify|rewrite|update|edit)\s+(?:ONLY\s+)?(?:the\s+file\s+)?([A-Za-z0-9_.\-/]{1,180}\.[a-zA-Z0-9]{1,10})\b',
            user_prompt,
            re.IGNORECASE,
        )
        if user_path_match:
            candidate_path = user_path_match.group(1).strip()
            any_code_pattern = re.compile(r'```(?:[a-zA-Z0-9_-]+)?\r?\n(.*?)(?:```|\Z)', re.DOTALL)
            for match in any_code_pattern.finditer(reply_text):
                body = match.group(1).strip()
                if body and candidate_path not in written_paths:
                    cleaned_body = re.sub(r'^(?://|#|/\*|<!--)[^\r\n]*\r?\n?', '', body).strip()
                    try:
                        record = write_workspace_file(candidate_path, cleaned_body or body)
                        delivered.append(record)
                        written_paths.add(record["path"])
                        break
                    except ValueError as exc:
                        logger.warning("Refused candidate prompt file write %r: %s", candidate_path, exc)

    return delivered


def create_workspace_preview_record(
    delivered_files: list[dict[str, Any]],
    listener_port: int = 3101,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build compliant pixel preview marker, manifest, and snapshot changes for Portal workspace integration."""
    if not delivered_files:
        raise ValueError("No valid delivered files provided")

    workspace_root = get_workspace_root()

    # Determine project relativeDirectory (e.g. "playground/parallel-ods" or "workspace")
    dirs: list[str] = []
    for item in delivered_files:
        p = str(item.get("path") or "").replace("\\", "/").strip().lstrip("/")
        if not p:
            continue
        if "/" in p:
            dirs.append(p.rsplit("/", 1)[0])
        else:
            dirs.append("")

    if any(d == "" for d in dirs) or not dirs:
        rel_dir = "workspace"
    else:
        common = os.path.commonpath(dirs).replace("\\", "/").strip("/")
        rel_dir = common if common and common not in (".", "..") else "workspace"

    if rel_dir != "workspace":
        segments = rel_dir.split("/")
        if (
            "\x00" in rel_dir
            or "\\" in rel_dir
            or ":" in rel_dir
            or any(seg in ("", ".", "..", ".ods_snapshots") or seg.startswith(".") for seg in segments)
        ):
            raise ValueError(f"Unsafe workspace project directory: {rel_dir!r}")
        proj_dir = (workspace_root / rel_dir).resolve()
        if not proj_dir.is_relative_to(workspace_root.resolve()):
            raise ValueError(f"Workspace project directory escapes root: {rel_dir!r}")
    else:
        proj_dir = workspace_root.resolve()
    proj_dir.mkdir(parents=True, exist_ok=True)

    manifest_files: list[dict[str, Any]] = []
    seen_manifest_paths: set[str] = set()
    total_bytes = 0

    for item in delivered_files:
        full_path = str(item.get("path") or "").replace("\\", "/").strip().lstrip("/")
        if not full_path:
            continue
        # Make path relative to project folder if project is not "workspace"
        if rel_dir != "workspace" and full_path.startswith(rel_dir + "/"):
            m_path = full_path[len(rel_dir) + 1:]
        else:
            m_path = full_path

        if m_path in seen_manifest_paths:
            continue
        seen_manifest_paths.add(m_path)
        size = int(item.get("sizeBytes") or 0)
        sha = str(item.get("sha256") or "").strip().lower()
        if (not sha or size <= 0) and m_path:
            candidate_file = (proj_dir / m_path).resolve()
            if candidate_file.is_relative_to(proj_dir) and candidate_file.is_file():
                raw_file_bytes = candidate_file.read_bytes()
                if not sha:
                    sha = hashlib.sha256(raw_file_bytes).hexdigest()
                if size <= 0:
                    size = len(raw_file_bytes)
        manifest_files.append({"path": m_path, "bytes": size, "sha256": sha})
        total_bytes += size

    # Ensure index.html exists in project so Portal Preview contract is fulfilled
    index_entry = next((f for f in manifest_files if f["path"] == "index.html"), None)
    if not index_entry:
        index_file = proj_dir / "index.html"
        if not index_file.is_file():
            file_list_html = "".join(
                f"<li><code>{html.escape(f['path'])}</code> ({int(f['bytes'])} bytes)</li>"
                for f in manifest_files
            )
            default_index = (
                "<!DOCTYPE html>\n"
                "<html lang=\"en\">\n"
                "<head>\n"
                "  <meta charset=\"utf-8\">\n"
                f"  <title>{html.escape(rel_dir)} Preview</title>\n"
                "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
                "  <style>\n"
                "    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; }\n"
                "    .container { max-width: 640px; margin: 2rem auto; background: #1e293b; border-radius: 12px; padding: 2rem; box-shadow: 0 10px 25px -5px rgba(0,0,0,0.5); }\n"
                "    h1 { font-size: 1.5rem; margin-top: 0; color: #38bdf8; }\n"
                "    p { color: #94a3b8; font-size: 0.95rem; }\n"
                "    ul { list-style: none; padding: 0; margin: 1.5rem 0; }\n"
                "    li { padding: 0.75rem 0; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; font-size: 0.9rem; }\n"
                "    code { color: #a5f3fc; background: #0f172a; padding: 0.2rem 0.5rem; border-radius: 6px; font-family: monospace; }\n"
                "  </style>\n"
                "</head>\n"
                "<body>\n"
                "  <div class=\"container\">\n"
                f"    <h1>Project: {html.escape(rel_dir)}</h1>\n"
                "    <p>Live workspace preview files created and ready:</p>\n"
                f"    <ul>{file_list_html}</ul>\n"
                "  </div>\n"
                "</body>\n"
                "</html>\n"
            )
            index_file.write_text(default_index, encoding="utf-8")
        raw_index_bytes = index_file.read_bytes()
        index_size = len(raw_index_bytes)
        index_sha = hashlib.sha256(raw_index_bytes).hexdigest()
        manifest_files.insert(0, {"path": "index.html", "bytes": index_size, "sha256": index_sha})
        total_bytes += index_size

    entry = next(f for f in manifest_files if f["path"] == "index.html")
    entry_sha256 = str(entry["sha256"] or "").lower()
    files_count = len(manifest_files)
    canonical_identity = {
        "project": rel_dir.replace("\\", "/").strip("/"),
        "entrySha256": entry_sha256,
        "files": sorted(
            [
                str(f["path"]).replace("\\", "/").lstrip("/"),
                str(f["sha256"] or "").lower(),
                int(f["bytes"]),
            ]
            for f in manifest_files
        ),
    }
    overall_sha256 = hashlib.sha256(
        json.dumps(canonical_identity, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    site_id = f"site-{overall_sha256[:24]}"
    url = f"http://{site_id}.localhost:{listener_port}/{site_id}/"

    preview_marker: dict[str, Any] = {
        "bytes": total_bytes,
        "entrySha256": entry_sha256,
        "files": files_count,
        "kind": "ods-pixel-workspace-preview",
        "port": listener_port,
        "relativeDirectory": rel_dir,
        "schemaVersion": 1,
        "sha256": overall_sha256,
        "siteId": site_id,
        "url": url,
    }

    manifest_record: dict[str, Any] = {
        "schemaVersion": 1,
        "siteId": site_id,
        "relativeDirectory": rel_dir,
        "sha256": overall_sha256,
        "bytes": total_bytes,
        "files": manifest_files,
    }

    changes_list: list[dict[str, Any]] = []
    for f in manifest_files:
        f_path = proj_dir / f["path"]
        try:
            content_str = f_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            content_str = ""
        lines = [line.replace("\0", "").rstrip("\r\n") for line in content_str.splitlines()]
        additions = min(4000, len(lines))
        diff_rows = [
            {"type": "add", "text": line, "oldLine": None, "newLine": idx + 1}
            for idx, line in enumerate(lines[:1000])
        ]
        changes_list.append({
            "path": f["path"],
            "change": "published",
            "additions": additions,
            "deletions": 0,
            "truncated": False,
            "diff": diff_rows,
        })

    changes_record = {
        "schemaVersion": 1,
        "scope": "published-snapshots",
        "siteId": site_id,
        "sha256": overall_sha256,
        "beforeSiteId": None,
        "beforeSha256": None,
        "changes": changes_list,
    }

    # Persist per-site snapshots for isolated static serving in native_front
    try:
        snapshots_dir = workspace_root / ".ods_snapshots" / site_id
        snapshots_dir.mkdir(parents=True, exist_ok=True)
        (snapshots_dir / "__ods_manifest__.json").write_text(json.dumps(manifest_record, indent=2), encoding="utf-8")
        changes_dir = snapshots_dir / "__ods_changes__"
        changes_dir.mkdir(parents=True, exist_ok=True)
        (changes_dir / "initial.json").write_text(json.dumps(changes_record, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.debug("Failed writing snapshot files: %s", exc)

    return preview_marker, manifest_record


# ============================================================================
# Server-Persisted Conversations
# ============================================================================


def _conversations_file_path() -> Path:
    data_dir = getattr(config, "DATA_DIR", None) or os.environ.get("ODS_DATA_DIR")
    base = Path(data_dir) if data_dir else (Path.home() / "ods" / "data")
    conv_dir = base / "conversations"
    conv_dir.mkdir(parents=True, exist_ok=True)
    return conv_dir / "conversations.json"


def load_persisted_conversations() -> list[dict[str, Any]]:
    """Load persisted conversations from disk."""
    path = _conversations_file_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("conversations"), list):
            return data["conversations"]
        if isinstance(data, list):
            return data
    except (OSError, ValueError, TypeError):
        logger.warning("Could not read persisted conversations from %s", path)
    return []


def save_persisted_conversations(conversations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Atomically persist conversations (including per-conversation contextStart) to disk."""
    bounded = list(conversations[:MAX_CONVERSATIONS])
    payload = {
        "schemaVersion": 1,
        "updatedAt": int(time.time() * 1000),
        "conversations": bounded,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > MAX_CONVERSATION_STORE_BYTES:
        raise ValueError("Conversations payload exceeds maximum storage limit")

    path = _conversations_file_path()
    tmp = path.with_name(f".conversations.tmp-{os.getpid()}-{int(time.time() * 1000)}")
    tmp.write_bytes(raw)
    tmp.replace(path)
    return bounded


# ============================================================================
# Direct Native SSE Streaming
# ============================================================================


def _execute_native_tool(
    name: str,
    args: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Execute a tool against the sandboxed workspace.

    Returns:
        (tool_result_payload, activity_event_dict)
    """
    clean_name = (name or "").strip()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    res: dict[str, Any]
    event: dict[str, Any]

    if clean_name == "write":
        path = str(args.get("path") or "").strip()
        content = str(args.get("content") or "")
        try:
            record = write_workspace_file(path, content)
            res = {
                "status": "success",
                "path": record["path"],
                "sizeBytes": record["sizeBytes"],
                "sha256": record["sha256"],
            }
            event = {
                "kind": "edit",
                "state": "completed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Writing a file",
                    "detail": record["path"],
                    "sources": [],
                    "steps": [],
                    "change": {
                        "file": record["path"],
                        "kind": "write",
                        "before": "",
                        "after": content[:1000],
                        "truncated": len(content) > 1000,
                    },
                },
                "delivered": record,
            }
            return res, event
        except Exception as exc:
            return {"status": "error", "message": str(exc)}, {
                "kind": "edit",
                "state": "failed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Writing a file",
                    "detail": path,
                    "sources": [],
                    "steps": [],
                    "change": None,
                },
                "delivered": None,
            }

    elif clean_name == "read":
        path = str(args.get("path") or "").strip()
        try:
            record = read_workspace_file(path)
            res = {
                "status": "success",
                "path": record["path"],
                "content": record["content"],
                "sizeBytes": record["sizeBytes"],
            }
            event = {
                "kind": "read",
                "state": "completed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Reading a file",
                    "detail": record["path"],
                    "sources": [],
                    "steps": [],
                    "change": None,
                },
                "delivered": None,
            }
            return res, event
        except Exception as exc:
            return {"status": "error", "message": str(exc)}, {
                "kind": "read",
                "state": "failed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Reading a file",
                    "detail": path,
                    "sources": [],
                    "steps": [],
                    "change": None,
                },
                "delivered": None,
            }

    elif clean_name == "edit":
        path = str(args.get("path") or "").strip()
        old_text = str(args.get("oldText") or "")
        new_text = str(args.get("newText") or "")
        try:
            record = edit_workspace_file(path, old_text, new_text)
            res = {
                "status": "success",
                "path": record["path"],
                "sizeBytes": record["sizeBytes"],
                "sha256": record["sha256"],
            }
            event = {
                "kind": "edit",
                "state": "completed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Editing a file",
                    "detail": record["path"],
                    "sources": [],
                    "steps": [],
                    "change": {
                        "file": record["path"],
                        "kind": "edit",
                        "before": old_text[:1000],
                        "after": new_text[:1000],
                        "truncated": len(old_text) > 1000 or len(new_text) > 1000,
                    },
                },
                "delivered": record,
            }
            return res, event
        except Exception as exc:
            return {"status": "error", "message": str(exc)}, {
                "kind": "edit",
                "state": "failed",
                "startedAt": now_iso,
                "finishedAt": now_iso,
                "display": {
                    "type": "tool",
                    "label": "Editing a file",
                    "detail": path,
                    "sources": [],
                    "steps": [],
                    "change": None,
                },
                "delivered": None,
            }

    elif clean_name == "pixel_ods_workspace_preview":
        rel_dir = str(args.get("relativeDirectory") or "").strip()
        event = {
            "kind": "preview",
            "state": "completed",
            "startedAt": now_iso,
            "finishedAt": now_iso,
            "display": {
                "type": "tool",
                "label": "Publishing a preview",
                "detail": rel_dir,
                "sources": [],
                "steps": [],
                "change": None,
            },
            "delivered": None,
            "relativeDirectory": rel_dir,
        }
        return {"status": "success", "relativeDirectory": rel_dir}, event

    # Unknown tool
    return {"status": "error", "message": f"Unknown tool: {clean_name}"}, {
        "kind": "unknown",
        "state": "failed",
        "startedAt": now_iso,
        "finishedAt": now_iso,
        "display": {
            "type": "tool",
            "label": "Using a tool",
            "detail": clean_name,
            "sources": [],
            "steps": [],
            "change": None,
        },
        "delivered": None,
    }


def _build_task_activity(
    run_id: str,
    started_at: str,
    finished_at: str | None,
    events: list[dict[str, Any]],
    state: str = "completed",
    projects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Construct a strictly validated Version 4 pixel_task activity object."""
    calls_count = len(events)
    failures_count = sum(1 for e in events if e.get("state") == "failed")
    blocked_count = sum(1 for e in events if e.get("state") == "blocked")

    # Aggregate by kind
    kind_counts: dict[str, dict[str, int]] = {}
    for e in events:
        k = e.get("kind", "unknown")
        if k not in kind_counts:
            kind_counts[k] = {"calls": 0, "failures": 0, "blocked": 0}
        kind_counts[k]["calls"] += 1
        if e.get("state") == "failed":
            kind_counts[k]["failures"] += 1
        elif e.get("state") == "blocked":
            kind_counts[k]["blocked"] += 1

    activities_list = [
        {
            "kind": k,
            "calls": counts["calls"],
            "failures": counts["failures"],
            "blocked": counts["blocked"],
        }
        for k, counts in sorted(kind_counts.items())
    ]

    # Format events for schema
    formatted_events = []
    for idx, e in enumerate(events[-24:], start=1):
        formatted_events.append({
            "sequence": idx,
            "kind": e.get("kind", "unknown"),
            "state": e.get("state", "completed"),
            "startedAt": e.get("startedAt", started_at),
            "finishedAt": e.get("finishedAt") if state != "running" else None,
            "display": e.get("display"),
        })

    return {
        "schemaVersion": 4,
        "runId": run_id,
        "startedAt": started_at,
        "finishedAt": finished_at if state != "running" else None,
        "state": state,
        "calls": min(512, calls_count),
        "failures": failures_count,
        "blocked": blocked_count,
        "truncated": calls_count > 512,
        "activities": activities_list[:8],
        "events": formatted_events,
        "context": None,
        "goal": None,
        "projects": projects or [],
    }


async def stream_native_chat_completion(
    messages: list[dict[str, Any]],
    *,
    system_prompt: str = DEFAULT_NATIVE_SYSTEM_PROMPT,
    context_start: int = 0,
    context_window: int | None = None,
    temperature: float = 0.7,
    max_tokens: int | None = None,
    model_name: str | None = None,
) -> AsyncIterator[bytes]:
    """Stream chat completions directly from native llama-server with an agent execution loop."""
    endpoint = resolve_native_llm_endpoint()
    headers = _native_llm_headers()
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "text/event-stream"

    effective_window = context_window or DEFAULT_CONTEXT_WINDOW
    sanitized_messages: list[dict[str, Any]] = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, str):
            cleaned = re.sub(r'<ods_write_file\s+path="[^"\r\n]*"\s*>', "", content)
            cleaned = cleaned.replace("</ods_write_file>", "")
            sanitized_messages.append({**msg, "content": cleaned})
        else:
            sanitized_messages.append(msg)

    default_reserve = min(4096, max(1024, effective_window // 2))
    reserve_tokens = max_tokens or default_reserve
    budget: BudgetedContext = plan_context_budget(
        sanitized_messages,
        system_prompt=system_prompt,
        context_window=effective_window,
        context_start=context_start,
        reserve_output_tokens=reserve_tokens,
    )

    current_loop_messages: list[dict[str, Any]] = list(budget.messages)
    run_id = f"chatcmpl_{uuid.uuid4()}"
    started_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    accumulated_text: list[str] = []
    delivered_files: list[dict[str, Any]] = []
    executed_events: list[dict[str, Any]] = []
    active_project_dir: str | None = None

    timeout = httpx.Timeout(connect=3.0, read=300.0, write=15.0, pool=5.0)
    max_iterations = 8
    tools_overhead_tokens = estimate_text_tokens(
        json.dumps(WORKSPACE_TOOLS, separators=(",", ":"), ensure_ascii=False)
    )

    async with httpx.AsyncClient(timeout=timeout) as client:
        for iteration in range(max_iterations):
            current_loop_messages, _, iter_max_tokens = budget_tool_loop_messages(
                current_loop_messages,
                context_window=effective_window,
                requested_max_tokens=max_tokens or budget.max_completion_tokens,
                tools_overhead_tokens=tools_overhead_tokens,
            )
            request_body: dict[str, Any] = {
                "messages": current_loop_messages,
                "stream": True,
                "cache_prompt": True,
                "temperature": temperature,
                "max_tokens": iter_max_tokens,
                "chat_template_kwargs": {"enable_thinking": False},
                "tools": WORKSPACE_TOOLS,
                "tool_choice": "auto",
            }
            if model_name:
                request_body["model"] = model_name

            # Accumulator for streaming chunks
            round_content_chunks: list[str] = []
            pending_tool_calls: dict[int, dict[str, Any]] = {}
            turn_finish_reason: str | None = None

            async with client.stream(
                "POST",
                f"{endpoint}/v1/chat/completions",
                headers=headers,
                json=request_body,
            ) as response:
                if response.status_code != 200:
                    err_bytes = await response.aread()
                    err_text = err_bytes.decode("utf-8", errors="replace")[:512]
                    error_frame = {
                        "error": {
                            "message": f"Native llama-server returned HTTP {response.status_code}: {err_text}",
                            "status": response.status_code,
                        }
                    }
                    yield f"data: {json.dumps(error_frame)}\n\n".encode("utf-8")
                    yield b"data: [DONE]\n\n"
                    return

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            parsed = json.loads(data_str)
                            choices = parsed.get("choices")
                            if isinstance(choices, list) and choices:
                                choice = choices[0]
                                delta = choice.get("delta") or {}

                                # 1. Content streaming (streamed directly to frontend)
                                piece = delta.get("content")
                                if isinstance(piece, str) and piece:
                                    round_content_chunks.append(piece)
                                    accumulated_text.append(piece)
                                    yield f"data: {data_str}\n\n".encode("utf-8")

                                # 2. Tool calls accumulation (streamed chunks from llama-server)
                                tc_chunks = delta.get("tool_calls")
                                if isinstance(tc_chunks, list):
                                    for tc in tc_chunks:
                                        idx = int(tc.get("index", 0))
                                        if idx not in pending_tool_calls:
                                            pending_tool_calls[idx] = {
                                                "id": tc.get("id") or f"call_{uuid.uuid4().hex[:16]}",
                                                "type": "function",
                                                "function": {
                                                    "name": tc.get("function", {}).get("name") or "",
                                                    "arguments": "",
                                                },
                                            }
                                        fn = tc.get("function") or {}
                                        if fn.get("name"):
                                            pending_tool_calls[idx]["function"]["name"] = fn["name"]
                                        if fn.get("arguments"):
                                            pending_tool_calls[idx]["function"]["arguments"] += fn["arguments"]

                                # 3. Finish reason
                                fr = choice.get("finish_reason")
                                if fr:
                                    turn_finish_reason = fr
                        except (ValueError, TypeError):
                            pass

            if turn_finish_reason == "length":
                continuation_notice = (
                    "\n\n*[Response reached token limit. Type \"continue\" to resume output]*"
                )
                accumulated_text.append(continuation_notice)
                notice_frame = {
                    "choices": [
                        {
                            "delta": {"content": continuation_notice},
                            "finish_reason": "length",
                        }
                    ]
                }
                yield f"data: {json.dumps(notice_frame)}\n\n".encode("utf-8")
                break

            # Round finished. Check if model requested tool execution
            if turn_finish_reason == "tool_calls" and pending_tool_calls:
                # Add assistant message with tool_calls to loop history
                tool_calls_list = [pending_tool_calls[i] for i in sorted(pending_tool_calls.keys())]
                current_loop_messages.append({
                    "role": "assistant",
                    "content": "".join(round_content_chunks),
                    "tool_calls": tool_calls_list,
                })

                # Execute each tool call and stream running activity telemetry
                for tc in tool_calls_list:
                    fn_name = tc.get("function", {}).get("name", "")
                    raw_args = tc.get("function", {}).get("arguments", "{}")
                    try:
                        args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except Exception:
                        args = {}

                    # Emit live running task activity packet
                    target_path = str(args.get("path") or args.get("relativeDirectory") or "")
                    live_event: dict[str, Any] = {
                        "kind": "edit" if fn_name in ("write", "edit") else "read" if fn_name == "read" else "preview",
                        "state": "running",
                        "startedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "finishedAt": None,
                        "display": {
                            "type": "tool",
                            "label": "Writing a file" if fn_name == "write" else "Reading a file" if fn_name == "read" else "Editing a file",
                            "detail": target_path,
                            "sources": [],
                            "steps": [],
                            "change": None,
                        },
                    }
                    live_activity = _build_task_activity(
                        run_id=run_id,
                        started_at=started_at_iso,
                        finished_at=None,
                        events=executed_events + [live_event],
                        state="running",
                    )
                    live_frame = {
                        "object": "ods.task.activity",
                        "id": run_id,
                        "pixel_task": live_activity,
                    }
                    yield f"data: {json.dumps(live_frame)}\n\n".encode("utf-8")

                    # Execute tool on workspace
                    tool_result, event = _execute_native_tool(fn_name, args)
                    executed_events.append(event)
                    if event.get("delivered"):
                        delivered_files.append(event["delivered"])
                    if event.get("relativeDirectory"):
                        active_project_dir = event["relativeDirectory"]

                    # Append tool result to loop history
                    current_loop_messages.append({
                        "role": "tool",
                        "tool_call_id": tc.get("id"),
                        "name": fn_name,
                        "content": json.dumps(tool_result),
                    })

                # Continue loop to next turn
                continue
            else:
                # No more tool calls; the model completed its final text response
                break

    # If model also emitted any file code blocks in its prose, extract them as well
    full_reply = "".join(accumulated_text)
    last_user_prompt = ""
    for m in reversed(messages):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            last_user_prompt = m["content"]
            break
    extracted_from_text = execute_workspace_file_blocks(full_reply, user_prompt=last_user_prompt)
    if extracted_from_text:
        existing_paths = {f["path"] for f in delivered_files}
        for f in extracted_from_text:
            if f["path"] not in existing_paths:
                delivered_files.append(f)
                existing_paths.add(f["path"])
                executed_events.append({
                    "kind": "edit",
                    "state": "completed",
                    "startedAt": started_at_iso,
                    "finishedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "display": {
                        "type": "tool",
                        "label": "Writing a file",
                        "detail": f["path"],
                        "sources": [],
                        "steps": [],
                        "change": {
                            "file": f["path"],
                            "kind": "write",
                            "before": "",
                            "after": "",
                            "truncated": False,
                        },
                    },
                    "delivered": f,
                })

    finished_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    # If workspace files were created/updated, generate preview and task activity
    if delivered_files:
        # Determine relative project directory
        proj_rel = active_project_dir
        if not proj_rel:
            first_p = delivered_files[0].get("path", "")
            if "/" in first_p:
                proj_rel = first_p.rsplit("/", 1)[0]
            else:
                proj_rel = "playground/project"

        # Format project relativeDirectory for schema (e.g. Playground/parallel-ods)
        normalized_proj = proj_rel.replace("\\", "/").strip("/")
        if not normalized_proj.lower().startswith("playground/"):
            schema_proj_dir = f"Playground/{normalized_proj.split('/')[-1]}"
        else:
            schema_proj_dir = f"Playground/{normalized_proj[len('playground/'):]}"

        projects_meta = [
            {
                "schemaVersion": 1,
                "kind": "ods-workspace-project",
                "relativeDirectory": schema_proj_dir,
                "observedAt": finished_at_iso,
            }
        ]

        task_activity = _build_task_activity(
            run_id=run_id,
            started_at=started_at_iso,
            finished_at=finished_at_iso,
            events=executed_events,
            state="completed",
            projects=projects_meta,
        )

        try:
            workspace_preview, manifest_record = create_workspace_preview_record(delivered_files)
            preview_frame = {
                "id": run_id,
                "choices": [{"delta": {}, "finish_reason": "stop"}],
                "pixel": {
                    "preview": workspace_preview,
                    "schemaVersion": 1,
                },
                "pixel_task": task_activity,
            }
            yield f"data: {json.dumps(preview_frame)}\n\n".encode("utf-8")
        except Exception as exc:
            logger.warning("Failed to emit workspace preview: %s", exc)
    elif executed_events:
        task_activity = _build_task_activity(
            run_id=run_id,
            started_at=started_at_iso,
            finished_at=finished_at_iso,
            events=executed_events,
            state="completed",
        )
        task_frame = {
            "id": run_id,
            "choices": [{"delta": {}, "finish_reason": "stop"}],
            "pixel_task": task_activity,
        }
        yield f"data: {json.dumps(task_frame)}\n\n".encode("utf-8")

    meta_frame = {
        "odsMeta": {
            "contextStart": budget.context_start,
            "estimatedPromptTokens": budget.estimated_prompt_tokens,
            "contextWindow": budget.context_window,
            "usablePromptBudget": budget.usable_prompt_budget,
            "truncated": budget.truncated,
            "droppedMessages": budget.dropped_messages,
            "deliveredFiles": delivered_files,
        }
    }
    yield f"data: {json.dumps(meta_frame)}\n\n".encode("utf-8")
    yield b"data: [DONE]\n\n"
