"""Tests for Windows Desktop Portal integration, context limits, chat deletion, and model management."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException, Response

import config
from context_budget import plan_context_budget
import native_llm
from routers import models, pixel, pixel_images


@pytest.mark.asyncio
async def test_stream_native_chat_completion_token_limit_notice():
    """Verify stream_native_chat_completion emits continuation hint when llama-server finishes with length."""
    fake_lines = [
        'data: {"choices": [{"delta": {"content": "const hp = 100;"}, "finish_reason": null}]}',
        'data: {"choices": [{"delta": {"content": "const dead = false;"}, "finish_reason": "length"}]}',
        "data: [DONE]",
    ]

    class FakeStreamResponse:
        status_code = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

        async def aiter_lines(self):
            for line in fake_lines:
                yield line

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

        def stream(self, *args, **kwargs):
            return FakeStreamResponse()

    messages = [{"role": "user", "content": "Write game code"}]
    with patch("native_llm.httpx.AsyncClient", FakeAsyncClient):
        chunks = []
        async for chunk in native_llm.stream_native_chat_completion(messages, context_window=8192):
            chunks.append(chunk.decode("utf-8"))

    joined = "".join(chunks)
    assert "Response reached token limit" in joined
    assert '"finish_reason": "length"' in joined
    assert "data: [DONE]" in joined


def test_context_budget_expanded_reservation():
    """Verify context budgeting reserves up to 4096 tokens when context window allows."""
    history = [{"role": "user", "content": "Hello"}]
    budget = plan_context_budget(history, context_window=8192)
    assert budget.max_completion_tokens == 4096

    budget_large = plan_context_budget(history, context_window=16384)
    assert budget_large.max_completion_tokens == 4096


@pytest.mark.asyncio
async def test_chat_deletion_succeeds_on_windows_desktop(monkeypatch):
    """Verify chat deletion succeeds cleanly on Windows Desktop without 503 error."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel_images, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel_images, "conversation_storage", AsyncMock(return_value={"completed": False}))
    monkeypatch.setattr(pixel, "_pixel_config", lambda: None)

    resp = Response()
    result = await pixel_images.delete_conversation_images("chat_test_123", resp, owner="test-owner")
    assert result == {"schemaVersion": 1, "deleted": True}


def test_models_management_proof_on_windows_desktop(monkeypatch):
    """Verify _model_management_proof reports managed=True and running=True when health is ok."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    fake_resp = MagicMock(status_code=200)

    with patch("httpx.Client.get", return_value=fake_resp):
        proof = models._model_management_proof()
        assert proof["managed"] is True
        assert proof["canActivate"] is True
        assert proof["running"] is True


def test_models_download_status_on_windows_desktop_idle(monkeypatch, tmp_path):
    """Verify model_download_status returns clean idle status on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "DATA_DIR", str(tmp_path))

    status = models.model_download_status(api_key="test-key")
    assert status.get("status") == "idle"
    assert status.get("active") is False
    assert status.get("isDownloading") is False


def test_models_activate_on_windows_desktop(monkeypatch, tmp_path):
    """Verify load_model activates local model on Windows Desktop without host-agent."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(
        models,
        "_find_loadable_model",
        lambda m: {"id": m, "name": "Qwen 3.5 2B", "gguf": "Qwen3.5-2B-Q4_K_M.gguf"},
    )
    fake_installed = [
        {"filename": "Qwen3.5-2B-Q4_K_M.gguf", "path": str(tmp_path / "Qwen3.5-2B-Q4_K_M.gguf")}
    ]
    with patch("native_llm.list_local_gguf_models", return_value=fake_installed), \
         patch("native_llm.restart_native_llama_server", return_value=True) as mock_restart:
        result = models.load_model("qwen3.5-2b-q4", None, api_key="test-key")
        assert result.get("status") == "reloaded"
        assert result.get("model") == "Qwen3.5-2B-Q4_K_M.gguf"
        mock_restart.assert_called_once()

        selection_file = tmp_path / "selected-model.json"
        assert selection_file.exists()
        saved = json.loads(selection_file.read_text(encoding="utf-8"))
        assert saved["ggufFile"] == "Qwen3.5-2B-Q4_K_M.gguf"
        receipt_file = tmp_path / "model-activation-receipt.json"
        assert receipt_file.exists()
        receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
        assert receipt["requestedModelId"] == "qwen3.5-2b-q4"


def test_native_downloader_status_normalization_and_stale_idle(monkeypatch, tmp_path):
    """Verify get_download_status normalizes 'completed' to 'complete' and turns stale terminal statuses into idle."""
    from datetime import datetime, timedelta, timezone
    import native_downloader

    monkeypatch.setattr(native_downloader, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(native_downloader, "INSTALL_DIR", str(tmp_path))

    status_file = tmp_path / "model-download-status.json"

    # 1. Fresh completed should normalize to complete
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    status_file.write_text(json.dumps({
        "status": "completed",
        "model": "granite-4.0-h-1b-Q4_K_M.gguf",
        "percent": 100.0,
        "updatedAt": now_iso,
    }), encoding="utf-8")

    st = native_downloader.get_download_status()
    assert st["status"] == "complete"
    assert st["model"] == "granite-4.0-h-1b-Q4_K_M.gguf"

    # 2. Stale complete (>10s) returns idle with lastTerminalStatus
    stale_iso = (datetime.now(timezone.utc) - timedelta(seconds=20)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    status_file.write_text(json.dumps({
        "status": "complete",
        "model": "granite-4.0-h-1b-Q4_K_M.gguf",
        "percent": 100.0,
        "updatedAt": stale_iso,
    }), encoding="utf-8")

    st_stale = native_downloader.get_download_status()
    assert st_stale["status"] == "idle"
    assert st_stale["active"] is False
    assert "lastTerminalStatus" in st_stale
    assert st_stale["lastTerminalStatus"]["status"] == "complete"


def test_restart_native_llama_server_logic(monkeypatch, tmp_path):
    """Verify restart_native_llama_server targets managed PID, respects dict GPU pref, and starts process."""
    fake_bin = tmp_path / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")
    fake_model = tmp_path / "model.gguf"
    fake_model.write_text("weights", encoding="utf-8")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: fake_bin)
    # Return real dict shape for high_performance
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "high_performance", "preferenceCode": 2, "preferDiscreteGpu": True},
    )

    killed: list[list[str]] = []
    spawned: list[list[str]] = []

    def fake_run(args, **kwargs):
        killed.append(args)
        return MagicMock(returncode=0)

    def fake_popen(cmd, **kwargs):
        spawned.append(cmd)
        mock_proc = MagicMock()
        mock_proc.pid = 4321
        mock_proc.poll.return_value = None
        return mock_proc

    class FakeHealthClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url, **kwargs):
            return MagicMock(status_code=200)

    monkeypatch.setattr("subprocess.run", fake_run)
    monkeypatch.setattr("subprocess.Popen", fake_popen)
    monkeypatch.setattr("httpx.Client", FakeHealthClient)

    # Pre-set a managed PID and verify process executable check
    monkeypatch.setattr(native_llm, "_read_managed_llama_pid", lambda: 1234)
    monkeypatch.setattr(native_llm, "_verify_managed_process_executable", lambda pid, expected_bin: pid == 1234)

    ok = native_llm.restart_native_llama_server(fake_model, context_length=8192, alias="test-alias", timeout_seconds=1.0)
    assert ok is True

    # Verify taskkill was called with /PID 1234 and never /IM llama-server.exe
    assert any("/PID" in k and "1234" in k for k in killed)
    assert not any("/IM" in k for k in killed)

    assert len(spawned) == 1
    cmd = spawned[0]
    assert str(fake_bin) in cmd
    assert "-m" in cmd
    assert str(fake_model) in cmd
    assert "-c" in cmd
    assert "8192" in cmd
    assert "--alias" in cmd
    assert "test-alias" in cmd
    assert "-ngl" in cmd
    assert "99" in cmd


def test_restart_native_llama_server_power_saving_mode(monkeypatch, tmp_path):
    """Verify that power_saving GPU preference produces -ngl 0 --device none."""
    fake_bin = tmp_path / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")
    fake_model = tmp_path / "model.gguf"
    fake_model.write_text("weights", encoding="utf-8")

    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: fake_bin)
    # Real dict shape for power_saving
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "power_saving", "preferenceCode": 1, "preferDiscreteGpu": False},
    )

    spawned: list[list[str]] = []

    def fake_popen(cmd, **kwargs):
        spawned.append(cmd)
        mock_proc = MagicMock()
        mock_proc.pid = 4322
        mock_proc.poll.return_value = None
        return mock_proc

    class FakeHealthClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url, **kwargs):
            return MagicMock(status_code=200)

    monkeypatch.setattr("subprocess.Popen", fake_popen)
    monkeypatch.setattr("httpx.Client", FakeHealthClient)
    monkeypatch.setattr(native_llm, "stop_managed_native_llama_server", lambda bin_path: None)

    ok = native_llm.restart_native_llama_server(fake_model, context_length=4096, timeout_seconds=1.0)
    assert ok is True
    assert len(spawned) == 1
    cmd = spawned[0]
    assert "-ngl" in cmd
    ngl_idx = cmd.index("-ngl")
    assert cmd[ngl_idx + 1] == "0"
    assert "--device" in cmd
    dev_idx = cmd.index("--device")
    assert cmd[dev_idx + 1] == "none"


def test_restart_native_llama_server_preserves_unrelated_process(monkeypatch, tmp_path):
    """Verify that an unrelated/foreign llama-server process is never terminated."""
    monkeypatch.setattr(sys, "platform", "win32")
    foreign_pid = 9999
    fake_bin = tmp_path / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")

    # With no managed PID, stop_managed_native_llama_server should do nothing
    killed: list[list[str]] = []
    monkeypatch.setattr(native_llm, "_read_managed_llama_pid", lambda: None)
    monkeypatch.setattr("subprocess.run", lambda args, **kwargs: killed.append(args))

    native_llm.stop_managed_native_llama_server(fake_bin)
    assert len(killed) == 0

    # If managed PID is 1111, but foreign PID is 9999, foreign PID is not killed
    monkeypatch.setattr(native_llm, "_read_managed_llama_pid", lambda: 1111)
    monkeypatch.setattr(native_llm, "_verify_managed_process_executable", lambda pid, b: pid == 1111)

    native_llm.stop_managed_native_llama_server(fake_bin)
    assert len(killed) == 1
    assert "1111" in killed[0]
    assert str(foreign_pid) not in killed[0]


def test_restart_native_llama_server_fallback_on_crash(monkeypatch, tmp_path):
    """Verify that if llama-server crashes at high context, it automatically retries with safe context 4096."""
    fake_bin = tmp_path / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")
    fake_model = tmp_path / "model.gguf"
    fake_model.write_text("weights", encoding="utf-8")

    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: fake_bin)
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "high_performance", "preferenceCode": 2, "preferDiscreteGpu": True},
    )

    attempts: list[list[str]] = []

    def fake_popen(cmd, **kwargs):
        attempts.append(cmd)
        mock_proc = MagicMock()
        # First attempt (at 16384) simulates a crash with returncode 1
        if len(attempts) == 1:
            mock_proc.poll.return_value = 1
        else:
            mock_proc.poll.return_value = None
        return mock_proc

    class FakeHealthClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url, **kwargs):
            return MagicMock(status_code=200)

    monkeypatch.setattr("subprocess.run", lambda *a, **kw: MagicMock(returncode=0))
    monkeypatch.setattr("subprocess.Popen", fake_popen)
    monkeypatch.setattr("httpx.Client", FakeHealthClient)

    ok = native_llm.restart_native_llama_server(fake_model, context_length=16384, alias="test-alias", timeout_seconds=1.0)
    assert ok is True
    assert len(attempts) == 2
    # First attempt used 16384
    assert "-c" in attempts[0]
    assert "16384" in attempts[0]
    # Second fallback attempt used safe 4096
    assert "-c" in attempts[1]
    assert "4096" in attempts[1]


@pytest.mark.asyncio
async def test_windows_desktop_offline_llm_never_queries_docker_host(monkeypatch):
    """Verify that when native LLM is offline/restarting in Windows Desktop profile, helper calls return None immediately and never attempt network calls to 'llama-server'."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    from routers import models
    import helpers

    # Mock native_llm status returning unavailable
    monkeypatch.setattr("native_llm.get_native_llm_status", AsyncMock(return_value={"available": False, "model": None}))

    # If any httpx call is made to "llama-server", fail the test
    async def forbidden_get(*args, **kwargs):
        url = str(args[0]) if args else str(kwargs.get("url", ""))
        if "llama-server" in url:
            pytest.fail(f"Attempted network call to unresolvable Docker host: {url}")
        return MagicMock(status_code=503)

    mock_client = MagicMock()
    mock_client.get = forbidden_get
    monkeypatch.setattr(helpers, "_get_httpx_client", AsyncMock(return_value=mock_client))

    # All these must return None/empty immediately without calling Docker hostname
    loaded = await models._discover_loaded_model()
    assert loaded is None

    loaded_helper = await helpers.get_loaded_model()
    assert loaded_helper is None

    ctx = await helpers.get_llama_context_size()
    assert ctx is None

    vision = await helpers.get_llama_vision_support()
    assert vision is None

    metrics = await helpers.get_llama_metrics()
    assert metrics["throughput_state"] == "unavailable"


@pytest.mark.asyncio
async def test_pixel_example_projects_on_windows_desktop(monkeypatch, tmp_path):
    """Verify /example-projects scans local workspace root on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel, "_pixel_config", lambda: None)

    proj_dir = tmp_path / "elf-of-doom"
    proj_dir.mkdir(parents=True)
    (proj_dir / "index.html").write_text("<h1>Elf of Doom</h1>", encoding="utf-8")

    with patch("native_llm.get_workspace_root", return_value=tmp_path):
        result = await pixel.pixel_example_projects()
        assert result.get("schemaVersion") == 1
        projects = result.get("projects")
        assert isinstance(projects, list)
        assert "elf-of-doom" in projects


@pytest.mark.asyncio
async def test_native_model_storage_status(monkeypatch, tmp_path):
    """Verify _model_storage_status returns real disk stats on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr("native_downloader.get_models_directory", lambda: tmp_path)

    storage = await models._model_storage_status()
    assert storage is not None
    assert "freeBytes" in storage
    assert "totalBytes" in storage
    assert storage["freeBytes"] > 0


def test_native_model_download_dispatch(monkeypatch, tmp_path):
    """Verify download_model dispatches to native downloader on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(
        models,
        "_find_model_in_library",
        lambda m: {
            "id": m,
            "gguf_file": "TestModel-Q4.gguf",
            "gguf_url": "https://example.com/test.gguf",
            "gguf_sha256": "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        },
    )

    with patch("native_downloader.start_native_model_download") as mock_start:
        mock_start.return_value = {"status": "starting", "model": "TestModel-Q4.gguf", "active": True}
        result = models.download_model("test-model", api_key="test-key")
        assert result["status"] == "starting"
        assert result["model"] == "TestModel-Q4.gguf"
        mock_start.assert_called_once()


def test_native_model_delete_dispatch(monkeypatch, tmp_path):
    """Verify delete_model dispatches to native downloader on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(
        models,
        "_find_model_in_library",
        lambda m: {"id": m, "gguf_file": "TestModel-Q4.gguf"},
    )

    with patch("native_downloader.delete_native_model_file") as mock_del:
        mock_del.return_value = {"status": "deleted", "deletedFiles": 1}
        result = models.delete_model("test-model", api_key="test-key")
        assert result["status"] == "deleted"
        mock_del.assert_called_once_with("TestModel-Q4.gguf", None)


def test_create_workspace_preview_record():
    """Verify create_workspace_preview_record produces schemaVersion 1 compliant preview and manifest."""
    files = [
        {"path": "index.html", "sizeBytes": 120, "sha256": "a" * 64},
        {"path": "game.js", "sizeBytes": 300, "sha256": "b" * 64},
    ]
    preview, manifest = native_llm.create_workspace_preview_record(files, listener_port=3101)

    # Check preview keys and constraints required by Portal's parseVerifiedPreviewFrame
    assert preview["schemaVersion"] == 1
    assert preview["kind"] == "ods-pixel-workspace-preview"
    assert preview["port"] == 3101
    assert preview["relativeDirectory"] == "workspace"
    assert preview["files"] == 2
    assert preview["bytes"] == 420
    assert len(preview["sha256"]) == 64
    assert len(preview["entrySha256"]) == 64
    assert preview["siteId"].startswith("site-")
    assert len(preview["siteId"]) == 29
    assert preview["url"] == f"http://{preview['siteId']}.localhost:3101/{preview['siteId']}/"

    # Check manifest
    assert manifest["schemaVersion"] == 1
    assert manifest["siteId"] == preview["siteId"]
    assert manifest["sha256"] == preview["sha256"]
    assert manifest["bytes"] == 420
    assert len(manifest["files"]) == 2


@pytest.mark.asyncio
async def test_native_front_pixel_preview_serving(tmp_path, monkeypatch):
    """Verify _handle_pixel_preview serves workspace files and manifests."""
    import native_front

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "index.html").write_text("<h1>Hello Game</h1>", encoding="utf-8")

    site_id = "site-" + "c" * 24
    manifest_data = {
        "schemaVersion": 1,
        "siteId": site_id,
        "relativeDirectory": "workspace",
        "sha256": "d" * 64,
        "bytes": 19,
        "files": [{"path": "index.html", "bytes": 19, "sha256": "e" * 64}],
    }
    snap_dir = workspace / ".ods_snapshots" / site_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    (snap_dir / "__ods_manifest__.json").write_text(json.dumps(manifest_data), encoding="utf-8")

    monkeypatch.setenv("ODS_DATA_DIR", str(tmp_path))
    import config
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))

    sent_messages = []

    async def fake_send(msg):
        sent_messages.append(msg)

    # 1. Manifest request
    manifest_path = f"/pixel-preview/site-{'c' * 24}/__ods_manifest__.json"
    handled = await native_front._handle_pixel_preview({"type": "http"}, fake_send, manifest_path)
    assert handled is True
    assert any(m.get("status") == 200 for m in sent_messages)
    assert any(b"Hello Game" not in m.get("body", b"") and b"workspace_manifest" not in m.get("body", b"") and b'"schemaVersion": 1' in m.get("body", b"") for m in sent_messages)

    # 2. HTML index request
    sent_messages.clear()
    index_path = f"/pixel-preview/site-{'c' * 24}/index.html"
    handled = await native_front._handle_pixel_preview({"type": "http"}, fake_send, index_path)
    assert handled is True
    assert any(m.get("status") == 200 for m in sent_messages)
    assert any(b"<h1>Hello Game</h1>" in m.get("body", b"") for m in sent_messages)

    # 3. Path traversal returns 404
    sent_messages.clear()
    traversal_path = f"/pixel-preview/site-{'c' * 24}/../../secret.txt"
    handled = await native_front._handle_pixel_preview({"type": "http"}, fake_send, traversal_path)
    assert handled is True
    assert any(m.get("status") == 404 for m in sent_messages)

    # 4. Changes endpoint returns valid snapshot changes
    sent_messages.clear()
    changes_dir = workspace / ".ods_snapshots" / f"site-{'c' * 24}" / "__ods_changes__"
    changes_dir.mkdir(parents=True, exist_ok=True)
    (changes_dir / "initial.json").write_text(json.dumps({
        "schemaVersion": 1,
        "scope": "published-snapshots",
        "siteId": f"site-{'c' * 24}",
        "sha256": "d" * 64,
        "beforeSiteId": None,
        "beforeSha256": None,
        "changes": [{
            "path": "index.html",
            "change": "published",
            "additions": 1,
            "deletions": 0,
            "truncated": False,
            "diff": [{"type": "add", "text": "<h1>Hello Game</h1>", "oldLine": None, "newLine": 1}],
        }],
    }), encoding="utf-8")

    changes_path = f"/pixel-preview/site-{'c' * 24}/__ods_changes__/initial.json"
    handled = await native_front._handle_pixel_preview({"type": "http"}, fake_send, changes_path)
    assert handled is True
    assert any(m.get("status") == 200 for m in sent_messages)
    assert any(b'"scope": "published-snapshots"' in m.get("body", b"") for m in sent_messages)


def test_workspace_comment_header_file_extraction(tmp_path, monkeypatch):
    """Verify execute_workspace_file_blocks extracts file path from first-line comments in code blocks."""
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(tmp_path / "workspace"))
    import native_llm

    reply = (
        "Here is the storage.js file with the window.ParallelStorage module implemented as requested:\n\n"
        "```javascript\n"
        "// playground/parallel-ods/storage.js\n\n"
        "/**\n"
        " * window.ParallelStorage Module\n"
        " */\n"
        "const STORAGE_KEY = 'parallel-ods-chats';\n"
        "```"
    )
    delivered = native_llm.execute_workspace_file_blocks(reply)
    assert len(delivered) == 1
    assert delivered[0]["path"] == "playground/parallel-ods/storage.js"
    saved = tmp_path / "workspace" / "playground" / "parallel-ods" / "storage.js"
    assert saved.is_file()
    assert "STORAGE_KEY" in saved.read_text(encoding="utf-8")


def test_workspace_candidate_prompt_file_extraction(tmp_path, monkeypatch):
    """Verify execute_workspace_file_blocks extracts candidate path from user prompt when block is unannotated."""
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(tmp_path / "workspace"))
    import native_llm

    user_prompt = "Remember to create ONLY playground/parallel-ods/storage.js and do not touch or create any other files."
    reply = (
        "Here is the code implemented:\n\n"
        "```javascript\n"
        "window.ParallelStorage = { init() {} };\n"
        "```"
    )
    delivered = native_llm.execute_workspace_file_blocks(reply, user_prompt=user_prompt)
    assert len(delivered) == 1
    assert delivered[0]["path"] == "playground/parallel-ods/storage.js"
    saved = tmp_path / "workspace" / "playground" / "parallel-ods" / "storage.js"
    assert saved.is_file()
    assert "ParallelStorage" in saved.read_text(encoding="utf-8")


def test_create_workspace_preview_record_project_subfolder(tmp_path, monkeypatch):
    """Verify project subfolders set relativeDirectory and auto-generate index.html preview."""
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(tmp_path / "workspace"))
    import native_llm

    files = [
        {"path": "playground/parallel-ods/storage.js", "sizeBytes": 1890, "sha256": "f" * 64},
    ]
    preview, manifest = native_llm.create_workspace_preview_record(files, listener_port=3101)

    assert preview["relativeDirectory"] == "playground/parallel-ods"
    assert preview["schemaVersion"] == 1
    assert preview["kind"] == "ods-pixel-workspace-preview"
    # Auto-generated index.html + storage.js = 2 files
    assert preview["files"] == 2
    assert len(manifest["files"]) == 2
    assert any(f["path"] == "index.html" for f in manifest["files"])
    assert any(f["path"] == "storage.js" for f in manifest["files"])

    # Check snapshots created on disk
    snap_changes = tmp_path / "workspace" / ".ods_snapshots" / preview["siteId"] / "__ods_changes__" / "initial.json"
    assert snap_changes.is_file()
    snap_data = json.loads(snap_changes.read_text(encoding="utf-8"))
    assert snap_data["scope"] == "published-snapshots"
    assert len(snap_data["changes"]) == 2


@pytest.mark.asyncio
async def test_windows_desktop_model_profile_and_recovery(monkeypatch):
    """Verify model profile and recovery endpoints return safe defaults on Windows Desktop."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)

    profile = await models.model_profile("qwen3.5-2b", api_key="test-key")
    assert profile == {"mode": "off", "modelId": "qwen3.5-2b", "profile": None}

    recheck = models.recheck_model_profile("qwen3.5-2b", api_key="test-key")
    assert recheck == {"status": "skipped", "modelId": "qwen3.5-2b"}

    recovery = models.model_recovery_status(api_key="test-key")
    assert json.loads(recovery.body) == {"status": "none", "recoverable": False}


@pytest.mark.asyncio
async def test_windows_desktop_list_models_and_download_status(monkeypatch):
    """Verify list_models and download_status succeed cleanly with native downloader."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(config, "INSTALL_DIR", "C:\\Users\\pratham\\ods")
    monkeypatch.setattr(config, "DATA_DIR", "C:\\Users\\pratham\\ods\\data")

    # 1. Download status
    status = models.model_download_status(api_key="test-key")
    assert isinstance(status, dict)
    assert "status" in status
    assert status.get("active") in (True, False)

    # 2. List models
    catalog = await models.list_models(api_key="test-key")
    assert isinstance(catalog, dict)
    assert "models" in catalog
    assert len(catalog["models"]) > 0
    assert catalog.get("odsMode") == "local"


@pytest.mark.asyncio
async def test_windows_desktop_model_benchmark(monkeypatch):
    """Verify benchmark endpoint works on Windows Desktop by calling native llama-server endpoint."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    fake_payload = {
        "models": [{"id": "qwen3.5-2b-q4", "status": "loaded", "contextLength": 4096}],
    }
    monkeypatch.setattr(models, "build_models_payload", lambda *args, **kwargs: fake_payload)
    monkeypatch.setattr(models, "_discover_loaded_model", AsyncMock(return_value="qwen3.5-2b-q4"))
    monkeypatch.setattr(models, "get_gpu_info", lambda: None)
    monkeypatch.setattr(models, "get_llama_context_size", AsyncMock(return_value=4096))
    monkeypatch.setattr(models, "_installed_model_paths", lambda: {})

    fake_response_data = {
        "usage": {
            "completion_tokens": 30,
        },
        "timings": {
            "predicted_n": 30,
            "predicted_ms": 1000.0,
        },
    }

    class FakeBenchmarkClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, json=None, headers=None):
            mock = MagicMock(status_code=200)
            mock.raise_for_status = MagicMock()
            mock.json = MagicMock(return_value=fake_response_data)
            return mock

    with patch("httpx.AsyncClient", FakeBenchmarkClient):
        res = await models._run_current_model_benchmark("qwen3.5-2b-q4", 64)
        assert res["model"] == "qwen3.5-2b-q4"
        assert res["tokensPerSecond"] > 0
        assert res["source"] == "local_benchmark"


def test_active_runtime_projection_accepts_windows_desktop():
    """Verify that active_runtime_projection accepts windows-desktop as valid local runtime source."""
    from runtime_projection import active_runtime_projection
    runtime = {
        "source": "windows-desktop",
        "model": "qwen 3.5 4b",
        "contextLength": 4096,
    }
    projected = active_runtime_projection({"activeRuntime": runtime})
    assert projected == runtime


@pytest.mark.asyncio
async def test_pixel_status_includes_windows_desktop_runtime(monkeypatch):
    """Verify that /api/pixel/status includes windows-desktop runtime projection."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(pixel, "_pixel_config", lambda: None)
    monkeypatch.setattr("native_llm.get_native_llm_status", AsyncMock(return_value={
        "available": True,
        "model": "qwen 3.5 4b",
        "contextLength": 4096,
        "vision": False,
    }))

    status = await pixel.pixel_status()
    assert status["available"] is True
    runtime = status.get("runtime")
    assert isinstance(runtime, dict)
    assert runtime["source"] == "windows-desktop"
    assert runtime["model"] == "qwen 3.5 4b"
    assert runtime["contextLength"] == 4096


def test_apply_env_updates_aborts_on_read_failure_and_preserves_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify _apply_env_updates raises on read failure and leaves original file untouched."""
    env_file = tmp_path / ".env"
    initial_content = "EXISTING_KEY=keep_me\nANOTHER_KEY=original_val\n"
    env_file.write_text(initial_content, encoding="utf-8")

    def failing_read(self: Path, *args: object, **kwargs: object) -> str:
        raise PermissionError("Access denied reading file")

    monkeypatch.setattr(Path, "read_text", failing_read)

    with pytest.raises(PermissionError, match="Access denied"):
        models._apply_env_updates(env_file, {"EXISTING_KEY": "new_val", "NEW_KEY": "val"})

    # Restore read_text to verify the file was not overwritten
    monkeypatch.undo()
    assert env_file.read_text(encoding="utf-8") == initial_content
    # Ensure no temporary file was left behind
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert tmp_files == []


def test_apply_env_updates_surfaces_write_failures_and_preserves_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify _apply_env_updates surfaces write/replace failures and cleans up tmp files."""
    env_file = tmp_path / ".env"
    initial_content = "EXISTING_KEY=keep_me\n"
    env_file.write_text(initial_content, encoding="utf-8")

    def failing_replace(src: str, dst: str) -> None:
        raise OSError("Disk locked or full")

    import os
    monkeypatch.setattr(os, "replace", failing_replace)

    with pytest.raises(OSError, match="Disk locked or full"):
        models._apply_env_updates(env_file, {"EXISTING_KEY": "new_val"})

    monkeypatch.undo()
    assert env_file.read_text(encoding="utf-8") == initial_content
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert tmp_files == []


def test_apply_env_updates_updates_in_place_and_preserves_unrelated_settings(tmp_path: Path) -> None:
    """Verify _apply_env_updates updates existing keys in place and appends new ones while preserving unrelated lines."""
    env_file = tmp_path / ".env"
    initial_content = (
        "# System configuration\n"
        "PORT=3101\n"
        "GGUF_FILE=old-model.gguf\n"
        "LLM_MODEL=old-alias\n"
        "CUSTOM_KEY=custom_value\n"
    )
    env_file.write_text(initial_content, encoding="utf-8")

    models._apply_env_updates(env_file, {
        "GGUF_FILE": "new-model.gguf",
        "CTX_SIZE": "8192",
    })

    updated_lines = env_file.read_text(encoding="utf-8").splitlines()
    assert "# System configuration" in updated_lines
    assert "PORT=3101" in updated_lines
    assert "GGUF_FILE=new-model.gguf" in updated_lines
    assert "LLM_MODEL=old-alias" in updated_lines
    assert "CUSTOM_KEY=custom_value" in updated_lines
    assert "CTX_SIZE=8192" in updated_lines


def test_activate_model_failed_restart_preserves_install_and_data_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify failed native llama restart raises HTTP 500 and preserves both INSTALL_DIR and DATA_DIR .env files."""
    install_dir = tmp_path / "install"
    data_dir = tmp_path / "data"
    install_dir.mkdir()
    data_dir.mkdir()

    install_env = install_dir / ".env"
    data_env = data_dir / ".env"

    install_initial = (
        "GGUF_FILE=original-model.gguf\n"
        "LLM_MODEL=original-alias\n"
        "CTX_SIZE=2048\n"
        "INSTALL_EXTRA=keep_install_setting\n"
    )
    data_initial = (
        "GGUF_FILE=original-model.gguf\n"
        "LLM_MODEL=original-alias\n"
        "CTX_SIZE=2048\n"
        "DATA_EXTRA=keep_data_setting\n"
    )
    install_env.write_text(install_initial, encoding="utf-8")
    data_env.write_text(data_initial, encoding="utf-8")

    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(models, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(
        models,
        "_find_loadable_model",
        lambda m: {"id": m, "name": "Target Model", "gguf": "target-model.gguf"},
    )
    fake_installed = [
        {"filename": "target-model.gguf", "path": str(install_dir / "target-model.gguf")}
    ]

    with patch("native_llm.list_local_gguf_models", return_value=fake_installed), \
         patch("native_llm.restart_native_llama_server", return_value=False) as mock_restart:
        with pytest.raises(HTTPException) as exc_info:
            models.load_model("target-model", None, api_key="test-key")

        assert exc_info.value.status_code == 500
        assert "Failed to start native llama-server" in str(exc_info.value.detail)
        mock_restart.assert_called_once()

    # Both .env files must be 100% untouched
    assert install_env.read_text(encoding="utf-8") == install_initial
    assert data_env.read_text(encoding="utf-8") == data_initial
    # selected-model.json should not exist
    assert not (data_dir / "selected-model.json").exists()


def test_activate_model_successful_restart_updates_install_and_data_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify successful native llama restart persists GGUF_FILE, LLM_MODEL, and CTX_SIZE to both .env files."""
    install_dir = tmp_path / "install"
    data_dir = tmp_path / "data"
    install_dir.mkdir()
    data_dir.mkdir()

    install_env = install_dir / ".env"
    data_env = data_dir / ".env"

    install_env.write_text("GGUF_FILE=old.gguf\nLLM_MODEL=old\nINSTALL_VAL=123\n", encoding="utf-8")
    data_env.write_text("GGUF_FILE=old.gguf\nLLM_MODEL=old\nDATA_VAL=456\n", encoding="utf-8")

    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(models, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(models, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(
        models,
        "_find_loadable_model",
        lambda m: {"id": m, "name": "New Model", "gguf": "new-model.gguf"},
    )
    fake_installed = [
        {"filename": "new-model.gguf", "path": str(install_dir / "new-model.gguf")}
    ]

    with patch("native_llm.list_local_gguf_models", return_value=fake_installed), \
         patch("native_llm.restart_native_llama_server", return_value=True) as mock_restart:
        result = models.load_model("new-model", None, api_key="test-key")
        assert result.get("status") == "reloaded"
        assert result.get("model") == "new-model.gguf"
        mock_restart.assert_called_once()

    install_lines = install_env.read_text(encoding="utf-8").splitlines()
    assert "GGUF_FILE=new-model.gguf" in install_lines
    assert "LLM_MODEL=new-model" in install_lines
    assert "INSTALL_VAL=123" in install_lines

    data_lines = data_env.read_text(encoding="utf-8").splitlines()
    assert "GGUF_FILE=new-model.gguf" in data_lines
    assert "LLM_MODEL=new-model" in data_lines
    assert "DATA_VAL=456" in data_lines

    selection_file = data_dir / "selected-model.json"
    assert selection_file.exists()
    saved = json.loads(selection_file.read_text(encoding="utf-8"))
    assert saved["ggufFile"] == "new-model.gguf"


def test_verify_managed_process_executable_fails_closed_without_matching_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify _verify_managed_process_executable fails closed on missing, failed, empty, or mismatched exe paths."""
    fake_bin = tmp_path / "runtimes" / "llama" / "llama-server.exe"
    fake_bin.parent.mkdir(parents=True)
    fake_bin.write_text("binary", encoding="utf-8")
    foreign_bin = tmp_path / "other" / "llama-server.exe"
    foreign_bin.parent.mkdir(parents=True)
    foreign_bin.write_text("foreign", encoding="utf-8")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(native_llm, "_read_managed_llama_pid", lambda: 1234)
    monkeypatch.setattr(native_llm, "_clear_managed_llama_pid", lambda: None)

    def _tasklist_match() -> MagicMock:
        return MagicMock(returncode=0, stdout='"llama-server.exe","1234","Console","1","12,000 K"\n')

    # Case 1: Both powershell.exe and wmic.exe are missing (FileNotFoundError)
    killed: list[list[str]] = []

    def run_missing_tools(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            return _tasklist_match()
        if exe in ("powershell.exe", "wmic.exe"):
            raise FileNotFoundError(exe)
        if exe == "taskkill.exe":
            killed.append(args)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr("subprocess.run", run_missing_tools)
    assert native_llm._verify_managed_process_executable(1234, fake_bin) is False
    native_llm.stop_managed_native_llama_server(fake_bin)
    assert killed == []

    # Case 2: Both executable-path queries return nonzero exit codes
    def run_failed_queries(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            return _tasklist_match()
        if exe in ("powershell.exe", "wmic.exe"):
            return MagicMock(returncode=1, stdout="", stderr="access denied")
        if exe == "taskkill.exe":
            killed.append(args)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr("subprocess.run", run_failed_queries)
    assert native_llm._verify_managed_process_executable(1234, fake_bin) is False
    native_llm.stop_managed_native_llama_server(fake_bin)
    assert killed == []

    # Case 3: Executable-path queries succeed with empty paths
    def run_empty_paths(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            return _tasklist_match()
        if exe == "powershell.exe":
            return MagicMock(returncode=0, stdout="   \n")
        if exe == "wmic.exe":
            return MagicMock(returncode=0, stdout="ExecutablePath=\n\n")
        if exe == "taskkill.exe":
            killed.append(args)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr("subprocess.run", run_empty_paths)
    assert native_llm._verify_managed_process_executable(1234, fake_bin) is False
    native_llm.stop_managed_native_llama_server(fake_bin)
    assert killed == []

    # Case 4: Mismatched executable path (foreign binary on disk) fails closed
    def run_mismatched_path(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            return _tasklist_match()
        if exe == "powershell.exe":
            return MagicMock(returncode=0, stdout=f"{foreign_bin}\n")
        if exe == "taskkill.exe":
            killed.append(args)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr("subprocess.run", run_mismatched_path)
    assert native_llm._verify_managed_process_executable(1234, fake_bin) is False
    native_llm.stop_managed_native_llama_server(fake_bin)
    assert killed == []

    # Case 5: Exact matching executable path verifies and permits termination
    def run_matching_path(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            return _tasklist_match()
        if exe == "powershell.exe":
            return MagicMock(returncode=0, stdout=f"{fake_bin}\n")
        if exe == "taskkill.exe":
            killed.append(args)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr("subprocess.run", run_matching_path)
    assert native_llm._verify_managed_process_executable(1234, fake_bin) is True
    native_llm.stop_managed_native_llama_server(fake_bin)
    assert killed == [["taskkill.exe", "/F", "/PID", "1234"]]


def test_restart_native_llama_server_two_failed_attempts_preserve_env_ctx_size(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify fallback retry preserves INSTALL_DIR and DATA_DIR .env files byte-for-byte when both launches fail."""
    install_dir = tmp_path / "install"
    data_dir = tmp_path / "data"
    install_dir.mkdir()
    data_dir.mkdir()

    install_env = install_dir / ".env"
    data_env = data_dir / ".env"
    install_initial = "CTX_SIZE=16384\nLLAMA_PORT=8085\nINSTALL_KEEP=yes\n"
    data_initial = "CTX_SIZE=16384\nLLAMA_PORT=8085\nDATA_KEEP=yes\n"
    install_env.write_bytes(install_initial.encode("utf-8"))
    data_env.write_bytes(data_initial.encode("utf-8"))
    orig_install_bytes = install_env.read_bytes()
    orig_data_bytes = data_env.read_bytes()

    fake_bin = install_dir / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")
    fake_model = install_dir / "model.gguf"
    fake_model.write_text("weights", encoding="utf-8")

    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: fake_bin)
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "high_performance", "preferenceCode": 2, "preferDiscreteGpu": True},
    )
    monkeypatch.setattr(native_llm, "stop_managed_native_llama_server", lambda *a, **kw: None)

    attempts: list[list[str]] = []

    def fake_popen_both_fail(cmd: list[str], **kwargs):
        attempts.append(cmd)
        mock_proc = MagicMock()
        mock_proc.pid = 5000 + len(attempts)
        mock_proc.poll.return_value = 1
        return mock_proc

    monkeypatch.setattr("subprocess.Popen", fake_popen_both_fail)

    ok = native_llm.restart_native_llama_server(fake_model, context_length=16384, alias="test-alias", timeout_seconds=1.0)
    assert ok is False
    assert len(attempts) == 2
    assert attempts[0][attempts[0].index("-c") + 1] == "16384"
    assert attempts[1][attempts[1].index("-c") + 1] == "4096"

    # Both .env files must remain byte-for-byte identical when fallback also fails
    assert install_env.read_bytes() == orig_install_bytes
    assert data_env.read_bytes() == orig_data_bytes

    # Now verify that when the second attempt (4096) succeeds, both .env files update CTX_SIZE=4096
    attempts.clear()

    def fake_popen_second_succeeds(cmd: list[str], **kwargs):
        attempts.append(cmd)
        mock_proc = MagicMock()
        mock_proc.pid = 6000 + len(attempts)
        mock_proc.poll.return_value = 1 if len(attempts) == 1 else None
        return mock_proc

    class FakeHealthClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url, **kwargs):
            return MagicMock(status_code=200)

    monkeypatch.setattr("subprocess.Popen", fake_popen_second_succeeds)
    monkeypatch.setattr("httpx.Client", FakeHealthClient)

    ok_retry = native_llm.restart_native_llama_server(fake_model, context_length=16384, alias="test-alias", timeout_seconds=1.0)
    assert ok_retry is True
    assert len(attempts) == 2
    assert "CTX_SIZE=4096" in install_env.read_text(encoding="utf-8").splitlines()
    assert "INSTALL_KEEP=yes" in install_env.read_text(encoding="utf-8").splitlines()
    assert "CTX_SIZE=4096" in data_env.read_text(encoding="utf-8").splitlines()
    assert "DATA_KEEP=yes" in data_env.read_text(encoding="utf-8").splitlines()


def test_activate_model_fallback_retry_persists_effective_4096_context_to_env_and_receipt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """End-to-end _activate_model / load_model + real restart_native_llama_server persists effective 4096 context after 16384 fallback."""
    install_dir = tmp_path / "install"
    data_dir = tmp_path / "data"
    install_dir.mkdir()
    data_dir.mkdir()

    install_env = install_dir / ".env"
    data_env = data_dir / ".env"
    install_env.write_bytes(b"CTX_SIZE=8192\nGGUF_FILE=old.gguf\nINSTALL_KEEP=yes\n")
    data_env.write_bytes(b"CTX_SIZE=8192\nGGUF_FILE=old.gguf\nDATA_KEEP=yes\n")

    fake_bin = install_dir / "llama-server.exe"
    fake_bin.write_text("binary", encoding="utf-8")
    fake_model = data_dir / "target-model.gguf"
    fake_model.write_text("weights", encoding="utf-8")

    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(models, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(models, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(models, "get_gpu_info", lambda: None)
    monkeypatch.setattr(
        models,
        "_find_loadable_model",
        lambda m: {"id": m, "name": "Target Model", "gguf": "target-model.gguf"},
    )
    monkeypatch.setattr(
        native_llm,
        "list_local_gguf_models",
        lambda: [{"filename": "target-model.gguf", "path": str(fake_model)}],
    )
    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: fake_bin)
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "high_performance", "preferenceCode": 2, "preferDiscreteGpu": True},
    )
    monkeypatch.setattr(native_llm, "stop_managed_native_llama_server", lambda *a, **kw: None)

    attempts: list[list[str]] = []

    def fake_popen(cmd: list[str], **kwargs):
        attempts.append(cmd)
        mock_proc = MagicMock()
        mock_proc.pid = 7100 + len(attempts)
        # First attempt at 16384 exits; second attempt at 4096 stays healthy
        mock_proc.poll.return_value = 1 if len(attempts) == 1 else None
        return mock_proc

    class FakeLlamaHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url: str, **kwargs):
            if url.endswith("/health"):
                return MagicMock(status_code=200)
            if url.endswith("/props"):
                return MagicMock(
                    status_code=200,
                    json=lambda: {"default_generation_settings": {"n_ctx": 4096}},
                )
            return MagicMock(status_code=404)

    monkeypatch.setattr("subprocess.Popen", fake_popen)
    monkeypatch.setattr("httpx.Client", FakeLlamaHttpClient)

    result = models.load_model(
        "target-model",
        {"context_length": 16384},
        api_key="test-key",
    )

    assert len(attempts) == 2
    assert attempts[0][attempts[0].index("-c") + 1] == "16384"
    assert attempts[1][attempts[1].index("-c") + 1] == "4096"
    assert result["status"] == "reloaded"
    assert result["contextLength"] == 4096

    install_lines = install_env.read_text(encoding="utf-8").splitlines()
    data_lines = data_env.read_text(encoding="utf-8").splitlines()
    assert "CTX_SIZE=4096" in install_lines
    assert "CTX_SIZE=16384" not in install_lines
    assert "INSTALL_KEEP=yes" in install_lines
    assert "CTX_SIZE=4096" in data_lines
    assert "CTX_SIZE=16384" not in data_lines
    assert "DATA_KEEP=yes" in data_lines

    receipt = json.loads((data_dir / "model-activation-receipt.json").read_text(encoding="utf-8"))
    assert receipt["contextLength"] == 4096
    assert receipt["ggufFile"] == "target-model.gguf"


@pytest.mark.asyncio
async def test_pixel_preview_strictly_isolates_projects_and_rejects_unknown_sites(tmp_path, monkeypatch):
    """Verify /pixel-preview binds strictly to each siteId's recorded project, isolates sibling projects, and 404s unknown sites."""
    import native_front
    import native_llm

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(workspace))
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))

    # Root app + two sibling nested projects all containing index.html
    root_rec = native_llm.write_workspace_file("index.html", "<h1>ROOT APP</h1>")
    a_rec = native_llm.write_workspace_file("project-a/index.html", "<h1>PROJECT A</h1>")
    b_index = native_llm.write_workspace_file("project-b/index.html", "<h1>PROJECT B</h1>")
    b_app = native_llm.write_workspace_file("project-b/sub/app.js", "window.APP = 'B';")

    root_preview, root_manifest = native_llm.create_workspace_preview_record([root_rec], listener_port=3101)
    a_preview, a_manifest = native_llm.create_workspace_preview_record([a_rec], listener_port=3101)
    b_preview, b_manifest = native_llm.create_workspace_preview_record([b_index, b_app], listener_port=3101)

    assert root_manifest["relativeDirectory"] == "workspace"
    assert a_manifest["relativeDirectory"] == "project-a"
    assert b_manifest["relativeDirectory"] == "project-b"
    assert b_preview["relativeDirectory"] == "project-b"

    # Seed legacy workspace_manifest.json to prove it can never override or impersonate missing/other sites
    (tmp_path / "workspace_manifest.json").write_text(json.dumps(root_manifest), encoding="utf-8")

    async def _preview_get(path: str, method: str = "GET"):
        sent: list[dict] = []

        async def fake_send(msg):
            sent.append(msg)

        handled = await native_front._handle_pixel_preview({"type": "http", "method": method}, fake_send, path)
        assert handled is True
        status = next(m["status"] for m in sent if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        return status, body

    # 1. Each siteId serves ONLY its own project's index.html and manifest
    st_b, body_b = await _preview_get(f"/pixel-preview/{b_preview['siteId']}/index.html")
    assert st_b == 200
    assert body_b == b"<h1>PROJECT B</h1>"

    st_b_sub, body_b_sub = await _preview_get(f"/pixel-preview/{b_preview['siteId']}/sub/app.js")
    assert st_b_sub == 200
    assert body_b_sub == b"window.APP = 'B';"

    st_a, body_a = await _preview_get(f"/pixel-preview/{a_preview['siteId']}/index.html")
    assert st_a == 200
    assert body_a == b"<h1>PROJECT A</h1>"

    st_root, body_root = await _preview_get(f"/pixel-preview/{root_preview['siteId']}/index.html")
    assert st_root == 200
    assert body_root == b"<h1>ROOT APP</h1>"

    # 2. Cross-project file lookup, parent traversal, and snapshot internals return 404
    for bad_path in (
        f"/pixel-preview/{a_preview['siteId']}/sub/app.js",
        f"/pixel-preview/{a_preview['siteId']}/../index.html",
        f"/pixel-preview/{a_preview['siteId']}/%2e%2e/project-b/index.html",
        f"/pixel-preview/{root_preview['siteId']}/.ods_snapshots/{b_preview['siteId']}/__ods_manifest__.json",
        f"/pixel-preview/{a_preview['siteId']}/__ods_changes__/../../secret.json",
    ):
        st, _ = await _preview_get(bad_path)
        assert st == 404, bad_path

    # 3. Unknown valid-shaped siteId returns 404 across static, manifest, and changes routes
    unknown_site = "site-" + "f" * 24
    for unknown_path in (
        f"/pixel-preview/{unknown_site}/index.html",
        f"/pixel-preview/{unknown_site}/",
        f"/pixel-preview/{unknown_site}/__ods_manifest__.json",
        f"/pixel-preview/{unknown_site}/__ods_changes__/initial.json",
    ):
        st, _ = await _preview_get(unknown_path)
        assert st == 404, unknown_path


@pytest.mark.asyncio
async def test_dashboard_gate_enforces_auth_on_pixel_preview(tmp_path, monkeypatch):
    """Verify DashboardGate blocks unauthenticated remote/cross-site requests to /pixel-preview/ with 401."""
    from fastapi import FastAPI
    import native_front
    import native_llm

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(workspace))

    rec = native_llm.write_workspace_file("my-app/index.html", "<h1>GATED PREVIEW</h1>")
    preview, _ = native_llm.create_workspace_preview_record([rec], listener_port=3101)

    app = FastAPI()
    app.add_middleware(native_front.DashboardGate)

    async def _send_scope(path: str, client: tuple[str, int], host: str, extra_headers=None):
        headers = [(b"host", host.encode("ascii"))]
        if extra_headers:
            headers.extend(extra_headers)
        scope = {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": headers,
            "client": client,
            "server": ("127.0.0.1", 3101),
        }
        sent: list[dict] = []

        async def _recv():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def _send(msg):
            sent.append(msg)

        await app(scope, _recv, _send)
        start = next(m for m in sent if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        return start["status"], dict((k.decode().lower(), v.decode()) for k, v in start["headers"]), body

    preview_path = f"/pixel-preview/{preview['siteId']}/index.html"

    # Remote unauthenticated caller gets 401 with sign-in header
    st_remote, hdr_remote, _ = await _send_scope(preview_path, ("192.168.1.50", 50000), "192.168.1.10:3101")
    assert st_remote == 401
    assert hdr_remote.get("x-ods-sign-in") == "required"

    # Cross-site fetch on loopback is also denied 401
    st_csrf, _, _ = await _send_scope(
        preview_path,
        ("127.0.0.1", 50001),
        "localhost:3101",
        extra_headers=[(b"sec-fetch-site", b"cross-site")],
    )
    assert st_csrf == 401

    # Trusted loopback caller gets 200 with isolated preview content
    st_local, _, body_local = await _send_scope(preview_path, ("127.0.0.1", 50002), "localhost:3101")
    assert st_local == 200
    assert body_local == b"<h1>GATED PREVIEW</h1>"


@pytest.mark.asyncio
async def test_local_chat_workspace_hides_and_blocks_ods_snapshots(tmp_path, monkeypatch):
    """Verify /api/local-chat/workspace/files hides .ods_snapshots metadata and blocks direct downloads."""
    from fastapi import HTTPException
    import native_llm
    from routers import local_chat

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(workspace))

    rec = native_llm.write_workspace_file("app/index.html", "<h1>App</h1>")
    preview, _ = native_llm.create_workspace_preview_record([rec], listener_port=3101)

    listed = await local_chat.list_workspace_files()
    paths = [f["path"] for f in listed["files"]]
    assert "app/index.html" in paths
    assert not any(".ods_snapshots" in p for p in paths)

    with pytest.raises(HTTPException) as exc_info:
        await local_chat.download_workspace_file(f".ods_snapshots/{preview['siteId']}/__ods_manifest__.json")
    assert exc_info.value.status_code == 400

    with pytest.raises(ValueError, match="Unsafe workspace file path"):
        native_llm.write_workspace_file(f".ods_snapshots/{preview['siteId']}/__ods_manifest__.json", "{}")
    with pytest.raises(ValueError, match="Unsafe workspace file path"):
        native_llm.read_workspace_file(f".ods_snapshots/{preview['siteId']}/__ods_manifest__.json")


def test_native_downloader_rejects_traversal_and_unsafe_urls(tmp_path, monkeypatch):
    """Verify native_downloader validates filenames and https:// URLs before deleting or downloading."""
    import native_downloader

    models_dir = tmp_path / "data" / "models"
    models_dir.mkdir(parents=True)
    monkeypatch.setattr(native_downloader, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(native_downloader, "INSTALL_DIR", str(tmp_path))

    env_file = tmp_path / "data" / ".env"
    env_file.write_text("KEEP=secret\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsafe model filename"):
        native_downloader.delete_native_model_file("../.env")
    assert env_file.is_file()

    with pytest.raises(ValueError, match="Unsafe model filename"):
        native_downloader.start_native_model_download("../evil.gguf", "https://huggingface.co/model.gguf")

    with pytest.raises(ValueError, match="https://"):
        native_downloader.start_native_model_download("valid.gguf", "file:///etc/passwd")


@pytest.mark.asyncio
async def test_pixel_preview_identity_prevents_project_and_equal_size_revision_collisions(tmp_path, monkeypatch):
    """Ensure preview siteId hashes project identity plus sorted file paths/hashes to prevent collisions."""
    import native_front
    import native_llm

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(workspace))
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))

    shared_index = "<!DOCTYPE html><html><body><script src='app.js'></script></body></html>"

    # 1. Repro case: two projects with identical index.html and equal-length differing app.js
    a_index = native_llm.write_workspace_file("project-a/index.html", shared_index)
    a_app = native_llm.write_workspace_file("project-a/app.js", "window.project='A';")
    b_index = native_llm.write_workspace_file("project-b/index.html", shared_index)
    b_app = native_llm.write_workspace_file("project-b/app.js", "window.project='B';")

    a_preview, a_manifest = native_llm.create_workspace_preview_record([a_index, a_app], listener_port=3101)
    b_preview, b_manifest = native_llm.create_workspace_preview_record([b_index, b_app], listener_port=3101)

    assert len("window.project='A';") == len("window.project='B';")
    assert a_preview["siteId"] != b_preview["siteId"]
    assert a_manifest["relativeDirectory"] == "project-a"
    assert b_manifest["relativeDirectory"] == "project-b"

    # 2. Byte-identical project-c (exact same files as project-a) must still get a distinct siteId
    c_index = native_llm.write_workspace_file("project-c/index.html", shared_index)
    c_app = native_llm.write_workspace_file("project-c/app.js", "window.project='A';")
    c_preview, c_manifest = native_llm.create_workspace_preview_record([c_index, c_app], listener_port=3101)
    assert c_manifest["relativeDirectory"] == "project-c"
    assert c_preview["siteId"] not in {a_preview["siteId"], b_preview["siteId"]}

    async def _preview_get(path: str):
        sent: list[dict] = []

        async def fake_send(msg):
            sent.append(msg)

        handled = await native_front._handle_pixel_preview({"type": "http", "method": "GET"}, fake_send, path)
        assert handled is True
        status = next(m["status"] for m in sent if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        return status, body

    # Publishing B and C must leave A's manifest & preview bound to A
    a_manifest_disk = json.loads(
        (workspace / ".ods_snapshots" / a_preview["siteId"] / "__ods_manifest__.json").read_text(encoding="utf-8")
    )
    assert a_manifest_disk["relativeDirectory"] == "project-a"

    st_a, body_a = await _preview_get(f"/pixel-preview/{a_preview['siteId']}/app.js")
    st_b, body_b = await _preview_get(f"/pixel-preview/{b_preview['siteId']}/app.js")
    assert st_a == 200 and body_a == b"window.project='A';"
    assert st_b == 200 and body_b == b"window.project='B';"

    # 3. Equal-sized non-entry-file revision in project-a must produce a new siteId
    a_app_rev2 = native_llm.write_workspace_file("project-a/app.js", "window.project='Z';")
    a_rev2_preview, _ = native_llm.create_workspace_preview_record([a_index, a_app_rev2], listener_port=3101)
    assert a_rev2_preview["siteId"] != a_preview["siteId"]
    st_a2, body_a2 = await _preview_get(f"/pixel-preview/{a_rev2_preview['siteId']}/app.js")
    assert st_a2 == 200 and body_a2 == b"window.project='Z';"

    # 4. Reordered delivered_files must deterministically yield the same siteId
    a_rev2_reordered, _ = native_llm.create_workspace_preview_record([a_app_rev2, a_index], listener_port=3101)
    assert a_rev2_reordered["siteId"] == a_rev2_preview["siteId"]

    # 5. Omitted sha256/sizeBytes metadata still hashes actual on-disk bytes and avoids collision
    no_meta_a, _ = native_llm.create_workspace_preview_record(
        [{"path": "project-a/index.html"}, {"path": "project-a/app.js"}], listener_port=3101
    )
    assert no_meta_a["siteId"] == a_rev2_preview["siteId"]


@pytest.mark.asyncio
async def test_stream_native_chat_completion_bounds_large_tool_read_in_loop(tmp_path, monkeypatch):
    """Ensure tool-loop iterations bound huge read results and recalculate max_tokens with intact call IDs."""
    from context_budget import estimate_message_tokens, estimate_text_tokens

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(workspace))

    large_content = ("const line = '0123456789abcdef';\n" * 2693) + ("x" * 20)
    assert len(large_content.encode("utf-8")) == 88889
    native_llm.write_workspace_file("app.js", large_content)

    recorded_bodies: list[dict] = []

    class FakeStreamResponse:
        def __init__(self, lines: list[str]):
            self.status_code = 200
            self._lines = lines

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

        async def aiter_lines(self):
            for line in self._lines:
                yield line

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

        def stream(self, method, url, **kwargs):
            body = kwargs["json"]
            recorded_bodies.append(json.loads(json.dumps(body)))
            if len(recorded_bodies) == 1:
                lines = [
                    'data: {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "call_large_read_1", "type": "function", "function": {"name": "read", "arguments": "{\\"path\\": \\"app.js\\"}"}}]}, "finish_reason": null}]}',
                    'data: {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]}',
                    "data: [DONE]",
                ]
            else:
                lines = [
                    'data: {"choices": [{"delta": {"content": "Summary of app.js complete."}, "finish_reason": null}]}',
                    'data: {"choices": [{"delta": {}, "finish_reason": "stop"}]}',
                    "data: [DONE]",
                ]
            return FakeStreamResponse(lines)

    with patch("native_llm.httpx.AsyncClient", FakeAsyncClient):
        chunks = []
        async for chunk in native_llm.stream_native_chat_completion(
            [{"role": "user", "content": "Inspect app.js"}],
            context_window=4096,
        ):
            chunks.append(chunk)

    assert len(recorded_bodies) == 2
    req2 = recorded_bodies[1]
    msgs2 = req2["messages"]

    assistant_tc = [m for m in msgs2 if m.get("role") == "assistant" and m.get("tool_calls")]
    tool_msgs = [m for m in msgs2 if m.get("role") == "tool"]
    assert len(assistant_tc) == 1
    assert len(tool_msgs) == 1
    assert assistant_tc[0]["tool_calls"][0]["id"] == "call_large_read_1"
    assert tool_msgs[0]["tool_call_id"] == "call_large_read_1"
    assert tool_msgs[0]["name"] == "read"

    tool_payload = json.loads(tool_msgs[0]["content"])
    assert tool_payload["status"] == "success"
    assert tool_payload["truncated"] is True
    assert tool_payload["originalSizeBytes"] == 88889
    assert len(tool_msgs[0]["content"].encode("utf-8")) < 12000

    tools_overhead = estimate_text_tokens(
        json.dumps(native_llm.WORKSPACE_TOOLS, separators=(",", ":"), ensure_ascii=False)
    )
    prompt_tokens = sum(estimate_message_tokens(m) for m in msgs2)
    assert req2["max_tokens"] >= 256
    assert prompt_tokens + tools_overhead + req2["max_tokens"] <= 4096


def test_budget_tool_loop_messages_preserves_pairs_and_recalculates_allowance():
    """Verify budget_tool_loop_messages drops whole atomic pairs, shares budget, and recalculates max_tokens."""
    from context_budget import budget_tool_loop_messages, estimate_message_tokens

    msgs: list[dict[str, Any]] = [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "Old question " + ("alpha " * 180)},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_old", "type": "function", "function": {"name": "read", "arguments": '{"path":"old.txt"}'}}],
        },
        {"role": "tool", "tool_call_id": "call_old", "name": "read", "content": json.dumps({"status": "success", "content": "old " * 400})},
        {"role": "user", "content": "Inspect both big.js and small.txt"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": "call_big", "type": "function", "function": {"name": "read", "arguments": '{"path":"big.js"}'}},
                {"id": "call_small", "type": "function", "function": {"name": "read", "arguments": '{"path":"small.txt"}'}},
            ],
        },
        {"role": "tool", "tool_call_id": "call_big", "name": "read", "content": json.dumps({"status": "success", "path": "big.js", "content": "B" * 20000, "sizeBytes": 20000})},
        {"role": "tool", "tool_call_id": "call_small", "name": "read", "content": json.dumps({"status": "success", "path": "small.txt", "content": "ok", "sizeBytes": 2})},
    ]

    bounded, prompt_tokens, max_out = budget_tool_loop_messages(
        msgs,
        context_window=4096,
        requested_max_tokens=2048,
        tools_overhead_tokens=450,
    )

    assert prompt_tokens == sum(estimate_message_tokens(m) for m in bounded)
    assert prompt_tokens + 450 + max_out <= 4096
    assert max_out >= 256

    # Every remaining tool message must have its matching assistant tool_call in bounded
    declared_ids = {
        tc["id"]
        for m in bounded
        if m.get("role") == "assistant"
        for tc in (m.get("tool_calls") or [])
    }
    tool_ids = [m["tool_call_id"] for m in bounded if m.get("role") == "tool"]
    assert set(tool_ids).issubset(declared_ids)
    assert {"call_big", "call_small"}.issubset(set(tool_ids))

    # Small sibling tool result stays intact while big.js is cleanly truncated
    small_payload = json.loads(next(m["content"] for m in bounded if m.get("tool_call_id") == "call_small"))
    big_payload = json.loads(next(m["content"] for m in bounded if m.get("tool_call_id") == "call_big"))
    assert small_payload["content"] == "ok"
    assert big_payload["truncated"] is True

    # Tight non-tool prompt triggers dynamic max_tokens reduction
    tight_msgs: list[dict[str, Any]] = [
        {"role": "system", "content": "System"},
        {"role": "user", "content": "word " * 1400},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_t", "type": "function", "function": {"name": "read", "arguments": '{"path":"t.txt"}'}}],
        },
        {"role": "tool", "tool_call_id": "call_t", "name": "read", "content": json.dumps({"status": "success", "content": "T" * 12000, "sizeBytes": 12000})},
    ]
    tight_bounded, tight_prompt_tokens, tight_max_out = budget_tool_loop_messages(
        tight_msgs,
        context_window=4096,
        requested_max_tokens=2048,
        tools_overhead_tokens=450,
    )
    assert tight_prompt_tokens + 450 + tight_max_out <= 4096
    assert 256 <= tight_max_out < 2048
    assert any(m.get("tool_call_id") == "call_t" for m in tight_bounded)


def test_budget_tool_loop_compacts_huge_write_tool_calls_and_assistant_prose(tmp_path, monkeypatch):
    """Verify oversized assistant write arguments/prose are compacted within budget and read_workspace_file rejects huge files."""
    from context_budget import budget_tool_loop_messages, estimate_message_tokens

    # 1. Huge 20KB write tool_call arguments on 4096 window must compact arguments while preserving call ID and path
    huge_write_args = json.dumps({"path": "index.html", "content": "<div>" + ("X" * 20000) + "</div>"})
    write_msgs: list[dict[str, Any]] = [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "Build dashboard"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_write_big", "type": "function", "function": {"name": "write", "arguments": huge_write_args}}],
        },
        {"role": "tool", "tool_call_id": "call_write_big", "name": "write", "content": '{"status":"success","path":"index.html","sizeBytes":20011}'},
    ]
    bounded_w, pt_w, mt_w = budget_tool_loop_messages(
        write_msgs,
        context_window=4096,
        requested_max_tokens=2048,
        tools_overhead_tokens=469,
    )
    assert pt_w == sum(estimate_message_tokens(m) for m in bounded_w)
    assert pt_w + 469 + mt_w <= 4096
    assert mt_w >= 256
    asst_w = next(m for m in bounded_w if m.get("role") == "assistant" and m.get("tool_calls"))
    assert asst_w["tool_calls"][0]["id"] == "call_write_big"
    compacted_args = json.loads(asst_w["tool_calls"][0]["function"]["arguments"])
    assert compacted_args["path"] == "index.html"
    assert compacted_args["truncated"] is True

    # 2. Huge 15KB assistant prose alongside tool_calls must compact without blowing 4096 budget
    prose_msgs: list[dict[str, Any]] = [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "Explain then read"},
        {
            "role": "assistant",
            "content": "P" * 15000,
            "tool_calls": [{"id": "call_p", "type": "function", "function": {"name": "read", "arguments": '{"path":"a.js"}'}}],
        },
        {"role": "tool", "tool_call_id": "call_p", "name": "read", "content": '{"status":"success","content":"ok","sizeBytes":2}'},
    ]
    bounded_p, pt_p, mt_p = budget_tool_loop_messages(
        prose_msgs,
        context_window=4096,
        requested_max_tokens=2048,
        tools_overhead_tokens=469,
    )
    assert pt_p == sum(estimate_message_tokens(m) for m in bounded_p)
    assert pt_p + 469 + mt_p <= 4096
    assert mt_p >= 256
    assert any(m.get("tool_call_id") == "call_p" for m in bounded_p)

    # 3. read_workspace_file refuses files above MAX_WORKSPACE_FILE_BYTES
    ws = tmp_path / "workspace"
    ws.mkdir()
    monkeypatch.setenv("ODS_WORKSPACE_DIR", str(ws))
    (ws / "oversized.txt").write_bytes(b"A" * 128)
    monkeypatch.setattr(native_llm, "MAX_WORKSPACE_FILE_BYTES", 64)
    with pytest.raises(ValueError, match="exceeds size limit"):
        native_llm.read_workspace_file("oversized.txt")


def test_install_to_first_model_switch_stops_recorded_pid_and_preserves_unrelated_listener(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify first model switch reads installer-recorded DATA_DIR/.llama-server.pid, stops only the owned PID, and spares foreign listeners."""
    install_dir = tmp_path / "ods"
    data_dir = install_dir / "data"
    appdata_llama = tmp_path / "appdata" / "runtimes" / "llama" / "llama-server.exe"
    foreign_llama = tmp_path / "foreign" / "llama-server.exe"
    data_dir.mkdir(parents=True)
    appdata_llama.parent.mkdir(parents=True)
    foreign_llama.parent.mkdir(parents=True)
    appdata_llama.write_text("owned-binary", encoding="utf-8")
    foreign_llama.write_text("foreign-binary", encoding="utf-8")

    model_a = install_dir / "models" / "model-a.gguf"
    model_b = install_dir / "models" / "model-b.gguf"
    model_a.parent.mkdir(parents=True)
    model_a.write_text("a", encoding="utf-8")
    model_b.write_text("b", encoding="utf-8")

    (install_dir / ".env").write_bytes(b"CTX_SIZE=4096\nGGUF_FILE=model-a.gguf\nLLAMA_PORT=48085\n")
    # Simulate Phase 6 installer writing the initial managed PID into DATA_DIR/.llama-server.pid
    owned_initial_pid = 42424
    foreign_listener_pid = 99999
    (data_dir / ".llama-server.pid").write_bytes(str(owned_initial_pid).encode("ascii"))

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(models, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(models, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(models, "get_gpu_info", lambda: None)
    monkeypatch.setattr(native_llm, "_MANAGED_LLAMA_PID", None)
    monkeypatch.setattr(native_llm, "find_llama_server_binary", lambda: appdata_llama)
    monkeypatch.setattr(
        native_llm,
        "read_windows_user_gpu_preference",
        lambda: {"mode": "high_performance", "preferenceCode": 2, "preferDiscreteGpu": True},
    )
    monkeypatch.setattr(
        models,
        "_find_loadable_model",
        lambda m: {"id": m, "name": "Model B", "gguf": "model-b.gguf"},
    )
    monkeypatch.setattr(
        native_llm,
        "list_local_gguf_models",
        lambda: [{"filename": "model-b.gguf", "path": str(model_b)}],
    )

    killed_pids: list[int] = []
    live_pids: dict[int, Path] = {
        owned_initial_pid: appdata_llama,
        foreign_listener_pid: foreign_llama,
    }

    def fake_subprocess_run(args: list[str], **kwargs):
        exe = args[0].lower()
        if exe == "tasklist.exe":
            pid_filter = args[args.index("/FI") + 1]
            pid = int(pid_filter.split("PID eq ")[1])
            if pid in live_pids:
                return MagicMock(returncode=0, stdout=f'"llama-server.exe","{pid}","Console","1","10,000 K"\n')
            return MagicMock(returncode=0, stdout="")
        if exe == "powershell.exe":
            cmd_str = args[-1]
            for pid, path in live_pids.items():
                if f"ProcessId={pid}" in cmd_str:
                    return MagicMock(returncode=0, stdout=f"{path}\n")
            return MagicMock(returncode=0, stdout="")
        if exe == "taskkill.exe":
            pid = int(args[args.index("/PID") + 1])
            assert pid == owned_initial_pid
            killed_pids.append(pid)
            live_pids.pop(pid, None)
            return MagicMock(returncode=0)
        raise AssertionError(f"Unexpected subprocess.run invocation: {args}")

    def fake_popen(cmd: list[str], **kwargs):
        mock_proc = MagicMock()
        mock_proc.pid = 51515
        mock_proc.poll.return_value = None
        return mock_proc

    class FakeHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url: str, **kwargs):
            if url.endswith("/health"):
                return MagicMock(status_code=200)
            if url.endswith("/props"):
                return MagicMock(status_code=200, json=lambda: {"default_generation_settings": {"n_ctx": 4096}})
            return MagicMock(status_code=404)

    monkeypatch.setattr("subprocess.run", fake_subprocess_run)
    monkeypatch.setattr("subprocess.Popen", fake_popen)
    monkeypatch.setattr("httpx.Client", FakeHttpClient)

    result = models.load_model("model-b", {"context_length": 4096}, api_key="test-key")
    assert result["status"] == "reloaded"
    assert killed_pids == [owned_initial_pid]
    assert foreign_listener_pid in live_pids
    assert (data_dir / ".llama-server.pid").read_text(encoding="utf-8").strip() == "51515"
