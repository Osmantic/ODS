"""Tests for Milestone PR 4: Figma-style In-App Native Software Updater."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
import main
import security
from native_updater import (
    UpdateTransactionBusyError,
    _extract_safe_zip,
    apply_staged_update,
    get_native_updater_state,
    reset_native_updater_state,
    stage_native_update,
)


def _make_minimal_pe_bytes(tag: bytes = b"ODS") -> bytes:
    """Construct a structurally valid minimal Windows PE binary payload for update tests."""
    buf = bytearray(0x80)
    buf[0:2] = b"MZ"
    buf[60:64] = (0x40).to_bytes(4, "little")
    buf[0x40:0x44] = b"PE\x00\x00"
    return bytes(buf) + tag


def _make_zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


class _FakeStreamResponse:
    def __init__(self, payload: bytes, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code
        self.headers = {"content-length": str(len(payload))}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def aiter_bytes(self, chunk_size: int = 65536):
        for i in range(0, len(self._payload), chunk_size):
            yield self._payload[i : i + chunk_size]


class _FakeAsyncClient:
    def __init__(self, payload: bytes, status_code: int = 200, **kwargs):
        self._payload = payload
        self._status_code = status_code

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def stream(self, method: str, url: str):
        return _FakeStreamResponse(self._payload, self._status_code)


def test_stage_and_apply_native_update_preserves_owner_env(tmp_path, monkeypatch):
    """Valid update stages with SHA-256 check, swaps atomically, and preserves owner .env keys."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    env_path = tmp_path / ".env"
    env_path.write_text(
        "ODS_VERSION=3.0.0\nDASHBOARD_PASSWORD=my-secret-pass\nLLM_MODEL=qwen3.5:2b\n",
        encoding="utf-8",
    )

    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(b"OLD_BINARY_V300")

    pe_v310 = _make_minimal_pe_bytes(b"NEW_BINARY_V310")
    zip_bytes = _make_zip_bytes(
        {
            "ODS.exe": pe_v310,
            "dashboard/index.html": b"<html>v3.1.0</html>",
        }
    )
    sha256_hex = hashlib.sha256(zip_bytes).hexdigest()

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_bytes, **kw)):
        state = asyncio.run(
            stage_native_update(
                target_version="v3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha256_hex,
                current_version="3.0.0",
            )
        )

    assert state["status"] == "staged"
    assert state["targetVersion"] == "3.1.0"
    assert state["progressPercent"] == 100

    applied = apply_staged_update(
        app_dir,
        verify_callback=lambda p: (p / "ODS.exe").read_bytes() == pe_v310,
    )
    assert applied["status"] == "applied"
    assert applied["currentVersion"] == "3.1.0"
    assert (app_dir / "ODS.exe").read_bytes() == pe_v310
    assert (app_dir / "dashboard" / "index.html").read_text(encoding="utf-8") == "<html>v3.1.0</html>"

    # Verify owner .env preserved while ODS_VERSION advanced
    env_text = env_path.read_text(encoding="utf-8")
    assert "ODS_VERSION=3.1.0" in env_text
    assert "DASHBOARD_PASSWORD=my-secret-pass" in env_text
    assert "LLM_MODEL=qwen3.5:2b" in env_text


def test_stage_rejects_sha256_mismatch(tmp_path, monkeypatch):
    """Tampered archive fails SHA-256 verification and is unlinked."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    reset_native_updater_state("3.0.0")

    zip_bytes = _make_zip_bytes({"ODS.exe": b"TAMPERED"})
    wrong_sha = "a" * 64

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_bytes, **kw)):
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            asyncio.run(
                stage_native_update(
                    target_version="3.1.0",
                    download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                    expected_sha256=wrong_sha,
                )
            )

    state = get_native_updater_state()
    assert state["status"] == "failed"
    assert "SHA-256 mismatch" in (state["error"] or "")


def test_extract_safe_zip_rejects_path_traversal(tmp_path):
    """Zip entries attempting directory traversal are rejected before extraction."""
    evil_zip = _make_zip_bytes({"../outside.txt": b"evil"})
    with pytest.raises(ValueError, match="Unsafe entry"):
        _extract_safe_zip(evil_zip, tmp_path / "dest")


def test_apply_rolls_back_automatically_on_verification_failure(tmp_path, monkeypatch):
    """If post-swap verification fails, the previous version is automatically restored."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    reset_native_updater_state("3.0.0")

    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(b"WORKING_V300")

    zip_bytes = _make_zip_bytes({"ODS.exe": _make_minimal_pe_bytes(b"BROKEN_V310")})
    sha256_hex = hashlib.sha256(zip_bytes).hexdigest()

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_bytes, **kw)):
        asyncio.run(
            stage_native_update(
                target_version="3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha256_hex,
                current_version="3.0.0",
            )
        )

    with pytest.raises(RuntimeError, match="automatically rolled back"):
        apply_staged_update(app_dir, verify_callback=lambda p: False)

    state = get_native_updater_state()
    assert state["status"] == "rolled_back"
    # Original binary was restored!
    assert (app_dir / "ODS.exe").read_bytes() == b"WORKING_V300"


def test_updater_router_endpoints(tmp_path, monkeypatch):
    """FastAPI endpoints /api/update/status, /api/update/native/stage, and /api/update/native/apply work end-to-end."""
    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(b"V300")

    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "INSTALL_DIR", str(app_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    (tmp_path / ".env").write_text("ODS_VERSION=3.0.0\n", encoding="utf-8")

    pe_v320 = _make_minimal_pe_bytes(b"V320")
    zip_bytes = _make_zip_bytes({"ODS.exe": pe_v320})
    sha256_hex = hashlib.sha256(zip_bytes).hexdigest()

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    status_resp = client.get("/api/update/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["currentVersion"] == "3.0.0"

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_bytes, **kw)):
        stage_resp = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.2.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                "expectedSha256": sha256_hex,
            },
        )
    assert stage_resp.status_code == 200
    assert stage_resp.json()["status"] == "staged"

    with patch("native_updater._default_launch_health_check", return_value=True):
        apply_resp = client.post(
            "/api/update/native/apply",
            headers=headers,
            json={"appDir": "C:\\fake\\untrusted\\path"},
        )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["status"] == "applied"
    # Destination derived from config.INSTALL_DIR, ignoring untrusted appDir
    assert (app_dir / "ODS.exe").read_bytes() == pe_v320


def test_updater_routes_require_windows_desktop_profile(monkeypatch):
    """Native update routes return 400 when WINDOWS_DESKTOP_PROFILE is False."""
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", False)
    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    stage_resp = client.post(
        "/api/update/native/stage",
        headers=headers,
        json={"targetVersion": "3.2.0", "downloadUrl": "https://example.com/a.zip", "expectedSha256": "0" * 64},
    )
    assert stage_resp.status_code == 400
    assert "Windows Desktop profile" in stage_resp.json()["detail"]

    apply_resp = client.post(
        "/api/update/native/apply",
        headers=headers,
        json={},
    )
    assert apply_resp.status_code == 400
    assert "Windows Desktop profile" in apply_resp.json()["detail"]


def test_updater_rejects_payload_missing_executable(tmp_path, monkeypatch):
    """An archive missing ODS.exe (e.g. only README.txt) is rejected and previous app is preserved."""
    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(b"ORIGINAL_EXE_V300")

    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "INSTALL_DIR", str(app_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    # ZIP with only README.txt
    readme_zip = _make_zip_bytes({"README.txt": b"Just a readme without binary."})
    sha256_hex = hashlib.sha256(readme_zip).hexdigest()

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(readme_zip, **kw)):
        stage_resp = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.2.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                "expectedSha256": sha256_hex,
            },
        )
    assert stage_resp.status_code == 200

    apply_resp = client.post(
        "/api/update/native/apply",
        headers=headers,
        json={},
    )
    # Fails with 409 because payload is missing ODS.exe
    assert apply_resp.status_code == 409
    assert "missing or invalid ODS.exe binary" in apply_resp.json()["detail"]

    # Original executable is preserved!
    assert (app_dir / "ODS.exe").read_bytes() == b"ORIGINAL_EXE_V300"


def test_stage_native_update_rejects_unsafe_target_version_and_preserves_backups(tmp_path, monkeypatch):
    """Unsafe target versions with dot segments, separators, or invalid chars are rejected before IO, preserving backups."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    updates_root = tmp_path / "updates"
    backup_dir = updates_root / "backup-3.0.0-12345"
    backup_dir.mkdir(parents=True)
    backup_file = backup_dir / "ODS.exe"
    backup_file.write_bytes(b"BACKUP_PAYLOAD_V300")

    downloads_dir = updates_root / "downloads"
    downloads_dir.mkdir(parents=True)
    archive_file = downloads_dir / "existing_package.zip"
    archive_file.write_bytes(b"EXISTING_ARCHIVE")

    dummy_sha = "0" * 64
    unsafe_targets = [
        "..",
        "../staged",
        "../../updates",
        "/etc/shadow",
        "C:\\Windows\\System32",
        "3.1.0/evil",
        "3.1.0\\evil",
        ":bad",
        ".",
        "...",
        "3.1.0..beta",
    ]

    for unsafe in unsafe_targets:
        with pytest.raises(ValueError, match="target_version"):
            asyncio.run(
                stage_native_update(
                    target_version=unsafe,
                    download_url="https://releases.open-dev-society.org/ods-update.zip",
                    expected_sha256=dummy_sha,
                    current_version="3.0.0",
                )
            )

    # Existing backup and archive must be completely intact
    assert backup_file.exists()
    assert backup_file.read_bytes() == b"BACKUP_PAYLOAD_V300"
    assert archive_file.exists()
    assert archive_file.read_bytes() == b"EXISTING_ARCHIVE"

    # Also test via endpoint that it returns HTTP 400 (not 502) and preserves backup
    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}
    resp = client.post(
        "/api/update/native/stage",
        headers=headers,
        json={
            "targetVersion": "..",
            "downloadUrl": "https://releases.open-dev-society.org/ods-update.zip",
            "expectedSha256": dummy_sha,
        },
    )
    assert resp.status_code == 400
    assert "Invalid target_version" in resp.json()["detail"]

    # Verify backup is still untouched
    assert backup_file.exists()
    assert backup_file.read_bytes() == b"BACKUP_PAYLOAD_V300"


def test_apply_staged_update_env_write_failure_preserves_owner_env_and_rolls_back(tmp_path, monkeypatch):
    """An injected write/replace failure during .env update rolls back the app and keeps owner settings byte-identical."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(b"ORIGINAL_WORKING_V300")

    env_path = tmp_path / ".env"
    initial_env_content = (
        "# Critical Owner Configuration\n"
        "ODS_VERSION=3.0.0\n"
        "DASHBOARD_PASSWORD=keep-my-secret-token\n"
        "PORT=3101\n"
        "LLM_MODEL=qwen3.5:2b\n"
        "CTX_SIZE=4096\n"
        "CUSTOM_VAR=do_not_truncate\n"
    )
    env_path.write_text(initial_env_content, encoding="utf-8")

    zip_bytes = _make_zip_bytes({"ODS.exe": _make_minimal_pe_bytes(b"NEW_BINARY_V310")})
    sha256_hex = hashlib.sha256(zip_bytes).hexdigest()

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_bytes, **kw)):
        asyncio.run(
            stage_native_update(
                target_version="3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha256_hex,
                current_version="3.0.0",
            )
        )

    # Injected atomic replace error during .env persistence
    with patch("native_updater.os.replace", side_effect=OSError("Injected simulated disk replace error")):
        with pytest.raises(RuntimeError, match="automatically rolled back"):
            apply_staged_update(app_dir)

    state = get_native_updater_state()
    assert state["status"] == "rolled_back"
    assert "Injected simulated disk replace error" in (state["error"] or "")

    # The application was restored to working binary
    assert (app_dir / "ODS.exe").read_bytes() == b"ORIGINAL_WORKING_V300"

    # Owner .env settings survived byte-for-byte identical!
    assert env_path.read_text(encoding="utf-8") == initial_env_content

    # No leftover .tmp files
    tmp_files = list(tmp_path.glob("*.tmp*"))
    assert not tmp_files


def test_concurrent_stage_and_apply_while_staging_keep_transaction_consistent(tmp_path, monkeypatch):
    """Overlapping stage or apply-while-staging requests are rejected with 409 without cross-contaminating 3.1.0 and 3.2.0."""
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    pe_310 = _make_minimal_pe_bytes(b"PAYLOAD_310")
    zip_310 = _make_zip_bytes({"ODS.exe": pe_310})
    sha_310 = hashlib.sha256(zip_310).hexdigest()

    pe_320 = _make_minimal_pe_bytes(b"PAYLOAD_320")
    zip_320 = _make_zip_bytes({"ODS.exe": pe_320})
    sha_320 = hashlib.sha256(zip_320).hexdigest()

    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    (app_dir / "ODS.exe").write_bytes(_make_minimal_pe_bytes(b"V300"))
    env_path = tmp_path / ".env"
    env_path.write_text("ODS_VERSION=3.0.0\n", encoding="utf-8")

    async def _run() -> dict:
        started_310 = asyncio.Event()
        release_310 = asyncio.Event()

        class _ControlledStream:
            def __init__(self, url: str):
                self._url = url
                self._payload = zip_310 if "3.1.0" in url else zip_320
                self.status_code = 200
                self.headers = {"content-length": str(len(self._payload))}

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def aiter_bytes(self, chunk_size: int = 65536):
                mid = max(1, len(self._payload) // 2)
                yield self._payload[:mid]
                if "3.1.0" in self._url:
                    started_310.set()
                    await release_310.wait()
                yield self._payload[mid:]

        class _ControlledClient:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            def stream(self, method: str, url: str):
                return _ControlledStream(url)

        _RealAsyncClient = httpx.AsyncClient
        with patch("native_updater.httpx.AsyncClient", lambda **kw: _ControlledClient(**kw)):
            task_310 = asyncio.create_task(
                stage_native_update(
                    target_version="3.1.0",
                    download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                    expected_sha256=sha_310,
                    current_version="3.0.0",
                )
            )
            await started_310.wait()

            # Overlapping 3.2.0 stage must be rejected while 3.1.0 is in flight
            with pytest.raises(UpdateTransactionBusyError):
                await stage_native_update(
                    target_version="3.2.0",
                    download_url="https://releases.open-dev-society.org/ods-3.2.0.zip",
                    expected_sha256=sha_320,
                    current_version="3.0.0",
                )

            # Applying while staging must also be rejected
            with pytest.raises(UpdateTransactionBusyError):
                apply_staged_update(app_dir)

            # FastAPI routes also map overlapping stage/apply attempts to HTTP 409
            headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}
            async with _RealAsyncClient(
                transport=httpx.ASGITransport(app=main.app),
                base_url="http://testserver",
            ) as async_client:
                busy_stage = await async_client.post(
                    "/api/update/native/stage",
                    headers=headers,
                    json={
                        "targetVersion": "3.2.0",
                        "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                        "expectedSha256": sha_320,
                    },
                )
                assert busy_stage.status_code == 409
                busy_apply = await async_client.post(
                    "/api/update/native/apply",
                    headers=headers,
                    json={},
                )
                assert busy_apply.status_code == 409

            release_310.set()
            return await task_310

    staged = asyncio.run(_run())
    assert staged["status"] == "staged"
    assert staged["targetVersion"] == "3.1.0"
    assert staged["expectedSha256"] == sha_310
    staged_dir = Path(staged["stagedDir"])
    assert staged_dir.name == "3.1.0"
    assert (staged_dir / "ODS.exe").read_bytes() == pe_310
    version_meta = json.loads((staged_dir / ".version").read_text(encoding="utf-8"))
    assert version_meta["version"] == "3.1.0"
    assert version_meta["sha256"] == sha_310

    with patch("native_updater._default_launch_health_check", return_value=True):
        applied = apply_staged_update(app_dir)
    assert applied["status"] == "applied"
    assert applied["currentVersion"] == "3.1.0"
    assert (app_dir / "ODS.exe").read_bytes() == pe_310
    assert "ODS_VERSION=3.1.0" in env_path.read_text(encoding="utf-8")


def test_apply_rejects_plain_text_ods_exe_and_preserves_prior_app_and_env(tmp_path, monkeypatch):
    """A plain-text file disguised as ODS.exe fails PE validation in production apply, keeping prior app and .env."""
    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    original_exe = _make_minimal_pe_bytes(b"ORIGINAL_EXE_V300")
    (app_dir / "ODS.exe").write_bytes(original_exe)

    env_path = tmp_path / ".env"
    original_env = "ODS_VERSION=3.0.0\nDASHBOARD_PASSWORD=secret-owner-pass\n"
    env_path.write_text(original_env, encoding="utf-8")

    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "INSTALL_DIR", str(app_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    fake_text_zip = _make_zip_bytes({"ODS.exe": b"This is plain text pretending to be ODS.exe"})
    sha256_hex = hashlib.sha256(fake_text_zip).hexdigest()

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(fake_text_zip, **kw)):
        stage_resp = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.2.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                "expectedSha256": sha256_hex,
            },
        )
    assert stage_resp.status_code == 200

    apply_resp = client.post("/api/update/native/apply", headers=headers, json={})
    assert apply_resp.status_code == 409
    assert "missing or invalid ODS.exe binary" in apply_resp.json()["detail"]
    assert (app_dir / "ODS.exe").read_bytes() == original_exe
    assert env_path.read_text(encoding="utf-8") == original_env


def test_apply_rolls_back_on_failed_runtime_health_check_and_preserves_env(tmp_path, monkeypatch):
    """Production apply runs runtime launch health check and rolls back binary + .env if launch fails."""
    app_dir = tmp_path / "app" / "current"
    app_dir.mkdir(parents=True)
    original_exe = _make_minimal_pe_bytes(b"ORIGINAL_EXE_V300")
    (app_dir / "ODS.exe").write_bytes(original_exe)

    env_path = tmp_path / ".env"
    original_env = "ODS_VERSION=3.0.0\nDASHBOARD_PASSWORD=secret-owner-pass\n"
    env_path.write_text(original_env, encoding="utf-8")

    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "INSTALL_DIR", str(app_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    valid_pe_zip = _make_zip_bytes({"ODS.exe": _make_minimal_pe_bytes(b"BROKEN_LAUNCH_V320")})
    sha256_hex = hashlib.sha256(valid_pe_zip).hexdigest()

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(valid_pe_zip, **kw)):
        stage_resp = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.2.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                "expectedSha256": sha256_hex,
            },
        )
    assert stage_resp.status_code == 200

    class _FailedProc:
        returncode = 1

    with patch("native_updater.subprocess.run", return_value=_FailedProc()) as mock_run:
        apply_resp = client.post("/api/update/native/apply", headers=headers, json={})

    assert mock_run.called
    assert apply_resp.status_code == 409
    assert "automatically rolled back" in apply_resp.json()["detail"]
    assert get_native_updater_state()["status"] == "rolled_back"
    assert (app_dir / "ODS.exe").read_bytes() == original_exe
    assert env_path.read_text(encoding="utf-8") == original_env


def test_apply_and_rollback_with_installer_layout_data_dir_inside_install_dir(tmp_path, monkeypatch):
    """Installer layout (DATA_DIR = INSTALL_DIR/data) applies and rolls back cleanly while preserving owner data."""
    install_dir = tmp_path / "ods"
    data_dir = install_dir / "data"
    conv_dir = data_dir / "conversations"
    models_dir = install_dir / "models"
    dash_api_dir = install_dir / "dashboard-api"
    conv_dir.mkdir(parents=True)
    models_dir.mkdir(parents=True)
    dash_api_dir.mkdir(parents=True)

    original_pe = _make_minimal_pe_bytes(b"INSTALLER_V300")
    (install_dir / "ODS.exe").write_bytes(original_pe)
    (dash_api_dir / "main.py").write_text("# v3.0.0\n", encoding="utf-8")

    conv_file = conv_dir / "chat.json"
    conv_file.write_text('{"messages": ["important-owner-chat"]}', encoding="utf-8")
    model_file = models_dir / "local-model.gguf"
    model_file.write_bytes(b"OWNER_GGUF_WEIGHTS")
    env_file = install_dir / ".env"
    env_file.write_text(
        "ODS_VERSION=3.0.0\nDASHBOARD_PASSWORD=keep-owner-secret\nCUSTOM_SETTING=keep\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    pe_v310 = _make_minimal_pe_bytes(b"INSTALLER_V310")
    zip_v310 = _make_zip_bytes(
        {
            "ODS.exe": pe_v310,
            "dashboard-api/main.py": b"# v3.1.0\n",
        }
    )
    sha_v310 = hashlib.sha256(zip_v310).hexdigest()

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {security.DASHBOARD_API_KEY}"}

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_v310, **kw)):
        stage_resp = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.1.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.1.0.zip",
                "expectedSha256": sha_v310,
            },
        )
    assert stage_resp.status_code == 200
    assert stage_resp.json()["status"] == "staged"

    with patch("native_updater._default_launch_health_check", return_value=True):
        apply_resp = client.post("/api/update/native/apply", headers=headers, json={})
    assert apply_resp.status_code == 200
    applied_body = apply_resp.json()
    assert applied_body["status"] == "applied"
    assert applied_body["currentVersion"] == "3.1.0"

    # Backup directory lives outside install_dir so shutil.move never moves install_dir into itself
    backup_path = Path(applied_body["backupDir"]).resolve()
    assert install_dir.resolve() not in backup_path.parents
    assert backup_path != install_dir.resolve()

    # Application files updated, while owner data/, models/, and .env settings stayed intact
    assert (install_dir / "ODS.exe").read_bytes() == pe_v310
    assert (dash_api_dir / "main.py").read_text(encoding="utf-8") == "# v3.1.0\n"
    assert conv_file.read_text(encoding="utf-8") == '{"messages": ["important-owner-chat"]}'
    assert model_file.read_bytes() == b"OWNER_GGUF_WEIGHTS"
    env_after = env_file.read_text(encoding="utf-8")
    assert "ODS_VERSION=3.1.0" in env_after
    assert "DASHBOARD_PASSWORD=keep-owner-secret" in env_after
    assert "CUSTOM_SETTING=keep" in env_after

    # Stage 3.2.0 and fail runtime verification -> automatic rollback must preserve owner data
    pe_v320 = _make_minimal_pe_bytes(b"BROKEN_V320")
    zip_v320 = _make_zip_bytes(
        {
            "ODS.exe": pe_v320,
            "dashboard-api/main.py": b"# broken 3.2.0\n",
        }
    )
    sha_v320 = hashlib.sha256(zip_v320).hexdigest()

    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_v320, **kw)):
        stage_320 = client.post(
            "/api/update/native/stage",
            headers=headers,
            json={
                "targetVersion": "3.2.0",
                "downloadUrl": "https://releases.open-dev-society.org/ods-3.2.0.zip",
                "expectedSha256": sha_v320,
            },
        )
    assert stage_320.status_code == 200

    class _FailedProc:
        returncode = 1

    with patch("native_updater.subprocess.run", return_value=_FailedProc()):
        rollback_resp = client.post("/api/update/native/apply", headers=headers, json={})
    assert rollback_resp.status_code == 409
    assert "automatically rolled back" in rollback_resp.json()["detail"]

    state_after_rollback = get_native_updater_state()
    assert state_after_rollback["status"] == "rolled_back"
    assert (install_dir / "ODS.exe").read_bytes() == pe_v310
    assert (dash_api_dir / "main.py").read_text(encoding="utf-8") == "# v3.1.0\n"
    assert conv_file.read_text(encoding="utf-8") == '{"messages": ["important-owner-chat"]}'
    assert model_file.read_bytes() == b"OWNER_GGUF_WEIGHTS"
    assert "ODS_VERSION=3.1.0" in env_file.read_text(encoding="utf-8")


def test_apply_initial_backup_move_failure_transitions_to_rolled_back_not_stuck_applying(
    tmp_path, monkeypatch
):
    """If the initial backup move fails, status becomes rolled_back (never stuck at applying) and files survive."""
    install_dir = tmp_path / "ods"
    data_dir = install_dir / "data"
    data_dir.mkdir(parents=True)

    original_pe = _make_minimal_pe_bytes(b"INSTALLER_V300")
    (install_dir / "ODS.exe").write_bytes(original_pe)
    owner_db = data_dir / "state.json"
    owner_db.write_text('{"ok": true}', encoding="utf-8")

    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    zip_v310 = _make_zip_bytes({"ODS.exe": _make_minimal_pe_bytes(b"INSTALLER_V310")})
    sha_v310 = hashlib.sha256(zip_v310).hexdigest()
    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_v310, **kw)):
        asyncio.run(
            stage_native_update(
                target_version="3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha_v310,
                current_version="3.0.0",
            )
        )

    with patch("native_updater.shutil.move", side_effect=OSError("Injected backup move error")):
        with pytest.raises(RuntimeError, match="automatically rolled back"):
            apply_staged_update(install_dir)

    state = get_native_updater_state()
    assert state["status"] == "rolled_back"
    assert "Injected backup move error" in (state["error"] or "")
    assert (install_dir / "ODS.exe").read_bytes() == original_pe
    assert owner_db.read_text(encoding="utf-8") == '{"ok": true}'


def test_apply_partial_copytree_failure_cleans_partial_dir_and_restores_backup(tmp_path, monkeypatch):
    """If copytree creates a partial directory and raises midway, rollback cleans it and restores the original tree."""
    install_dir = tmp_path / "ods"
    data_dir = install_dir / "data"
    dash_dir = install_dir / "dashboard"
    data_dir.mkdir(parents=True)
    dash_dir.mkdir(parents=True)

    original_pe = _make_minimal_pe_bytes(b"INSTALLER_V300")
    (install_dir / "ODS.exe").write_bytes(original_pe)
    (dash_dir / "index.html").write_text("<html>v3.0.0</html>", encoding="utf-8")
    (dash_dir / "app.js").write_text("console.log('v3.0.0');", encoding="utf-8")
    owner_chat = data_dir / "chat.json"
    owner_chat.write_text('{"chat": "preserve"}', encoding="utf-8")
    env_file = install_dir / ".env"
    orig_env = "ODS_VERSION=3.0.0\nOWNER_SECRET=stay\n"
    env_file.write_text(orig_env, encoding="utf-8")

    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    zip_v310 = _make_zip_bytes(
        {
            "ODS.exe": _make_minimal_pe_bytes(b"INSTALLER_V310"),
            "dashboard/index.html": b"<html>v3.1.0</html>",
            "dashboard/app.js": b"console.log('v3.1.0');",
        }
    )
    sha_v310 = hashlib.sha256(zip_v310).hexdigest()
    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_v310, **kw)):
        asyncio.run(
            stage_native_update(
                target_version="3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha_v310,
                current_version="3.0.0",
            )
        )

    def partial_copytree(src: str, dst: str, *args, **kwargs):
        dst_path = Path(dst)
        dst_path.mkdir(parents=True, exist_ok=True)
        (dst_path / "partial.tmp").write_text("incomplete write", encoding="utf-8")
        raise OSError("No space left on device")

    with patch("native_updater.shutil.copytree", side_effect=partial_copytree):
        with pytest.raises(RuntimeError, match="automatically rolled back"):
            apply_staged_update(install_dir)

    state = get_native_updater_state()
    assert state["status"] == "rolled_back"
    assert "No space left on device" in (state["error"] or "")
    assert not (dash_dir / "partial.tmp").exists()
    assert (dash_dir / "index.html").read_text(encoding="utf-8") == "<html>v3.0.0</html>"
    assert (dash_dir / "app.js").read_text(encoding="utf-8") == "console.log('v3.0.0');"
    assert (install_dir / "ODS.exe").read_bytes() == original_pe
    assert owner_chat.read_text(encoding="utf-8") == '{"chat": "preserve"}'
    assert env_file.read_text(encoding="utf-8") == orig_env


def test_apply_rollback_cleanup_failure_reports_failed_not_rolled_back(tmp_path, monkeypatch):
    """If cleaning a partial copy or restoring a backup fails during rollback, status is failed (not rolled_back)."""
    install_dir = tmp_path / "ods"
    data_dir = install_dir / "data"
    dash_dir = install_dir / "dashboard"
    data_dir.mkdir(parents=True)
    dash_dir.mkdir(parents=True)

    (install_dir / "ODS.exe").write_bytes(_make_minimal_pe_bytes(b"INSTALLER_V300"))
    (dash_dir / "index.html").write_text("<html>v3.0.0</html>", encoding="utf-8")

    monkeypatch.setattr(config, "INSTALL_DIR", str(install_dir))
    monkeypatch.setattr(config, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(config, "WINDOWS_DESKTOP_PROFILE", True)
    reset_native_updater_state("3.0.0")

    zip_v310 = _make_zip_bytes(
        {
            "ODS.exe": _make_minimal_pe_bytes(b"INSTALLER_V310"),
            "dashboard/index.html": b"<html>v3.1.0</html>",
        }
    )
    sha_v310 = hashlib.sha256(zip_v310).hexdigest()
    with patch("native_updater.httpx.AsyncClient", lambda **kw: _FakeAsyncClient(zip_v310, **kw)):
        asyncio.run(
            stage_native_update(
                target_version="3.1.0",
                download_url="https://releases.open-dev-society.org/ods-3.1.0.zip",
                expected_sha256=sha_v310,
                current_version="3.0.0",
            )
        )

    def partial_copytree(src: str, dst: str, *args, **kwargs):
        dst_path = Path(dst)
        dst_path.mkdir(parents=True, exist_ok=True)
        (dst_path / "locked.tmp").write_text("locked", encoding="utf-8")
        raise OSError("Disk full during copy")

    with patch("native_updater.shutil.copytree", side_effect=partial_copytree), \
         patch("native_updater.shutil.rmtree", side_effect=OSError("Permission denied")):
        with pytest.raises(RuntimeError, match="rollback failed"):
            apply_staged_update(install_dir)

    state = get_native_updater_state()
    assert state["status"] == "failed"
    assert "Disk full during copy" in (state["error"] or "")
    assert "rollback failed" in (state["error"] or "")


def test_extract_safe_zip_enforces_streaming_uncompressed_limit_and_rejects_symlinks(tmp_path, monkeypatch):
    """_extract_safe_zip enforces the streamed decompressed byte limit and rejects symlink entries."""
    import native_updater

    # 1. Even if a stream yields more decompressed bytes than info.file_size declares, streaming check aborts and unlinks target
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("ODS.exe", b"A" * 100)
    raw_zip = zip_buf.getvalue()

    class OversizedStream:
        def __init__(self):
            self._reads = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size: int = -1) -> bytes:
            self._reads += 1
            return (b"A" * 200) if self._reads <= 2 else b""

    monkeypatch.setattr(native_updater, "MAX_UPDATE_ARCHIVE_BYTES", 256)
    monkeypatch.setattr(zipfile.ZipFile, "open", lambda self, info, mode="r": OversizedStream())
    dest = tmp_path / "unzip"
    with pytest.raises(ValueError, match="maximum uncompressed size limit"):
        _extract_safe_zip(raw_zip, dest)
    assert not (dest / "ODS.exe").exists()

    # 2. POSIX symlink zip entry is rejected
    monkeypatch.undo()
    sym_buf = io.BytesIO()
    with zipfile.ZipFile(sym_buf, "w") as zf:
        info = zipfile.ZipInfo("link.txt")
        info.external_attr = (0o120777 << 16)
        zf.writestr(info, "/etc/passwd")
    with pytest.raises(ValueError, match="Symlink entry disallowed"):
        _extract_safe_zip(sym_buf.getvalue(), tmp_path / "symdest")
