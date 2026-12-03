"""Figma/Framer-style In-App Software Updater for ODS Windows Native Desktop.

Provides background version checking, SHA-256 verified update staging in
``%LOCALAPPDATA%\\ODS\\updates\\``, atomic directory swap (`current` <->
`previous`), owner `.env` preservation, and automatic rollback if post-swap
verification fails.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx

import config

logger = logging.getLogger(__name__)

MAX_UPDATE_ARCHIVE_BYTES = 512 * 1024 * 1024  # 512 MiB ceiling
MAX_UPDATE_ENTRIES = 8192
DEFAULT_HEALTH_CHECK_TIMEOUT_SECONDS = 10.0


class UpdateTransactionBusyError(RuntimeError):
    """Raised when an update stage/apply request overlaps an active transaction."""


@dataclass
class NativeUpdaterState:
    status: str = "idle"  # idle | checking | update_available | up_to_date | downloading | staged | applying | applied | rolled_back | failed
    current_version: str = "3.0.0"
    target_version: str | None = None
    download_url: str | None = None
    expected_sha256: str | None = None
    changelog_url: str | None = None
    release_notes: str | None = None
    progress_percent: int = 0
    bytes_downloaded: int = 0
    total_bytes: int = 0
    staged_dir: str | None = None
    backup_dir: str | None = None
    error: str | None = None
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "currentVersion": self.current_version,
            "targetVersion": self.target_version,
            "downloadUrl": self.download_url,
            "expectedSha256": self.expected_sha256,
            "changelogUrl": self.changelog_url,
            "releaseNotes": self.release_notes,
            "progressPercent": self.progress_percent,
            "bytesDownloaded": self.bytes_downloaded,
            "totalBytes": self.total_bytes,
            "stagedDir": self.staged_dir,
            "backupDir": self.backup_dir,
            "error": self.error,
            "updatedAt": int(self.updated_at * 1000),
        }


_updater_state = NativeUpdaterState()
_updater_lock = threading.Lock()
_active_operation: str | None = None


PRESERVED_OWNER_ENTRIES = frozenset({"data", "models", "logs", ".env"})


def _is_subpath(child: Path, parent: Path) -> bool:
    """Return True if child resolves inside parent (inclusive)."""
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def get_updates_root(app_dir: Path | None = None) -> Path:
    """Return the updates root directory outside app_dir/INSTALL_DIR so swaps never move into themselves."""
    base = Path(config.DATA_DIR) if config.DATA_DIR else (Path.home() / "ods" / "data")
    candidate = base / "updates"
    install_root = (
        app_dir.resolve()
        if app_dir is not None
        else (Path(config.INSTALL_DIR).resolve() if config.INSTALL_DIR else None)
    )
    if install_root is not None and _is_subpath(candidate, install_root):
        candidate = install_root.parent / f".{install_root.name}-updates"
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate.resolve()


def get_native_updater_state(current_version: str | None = None) -> dict[str, Any]:
    with _updater_lock:
        if current_version:
            _updater_state.current_version = current_version
        return _updater_state.to_dict()


def reset_native_updater_state(current_version: str = "3.0.0") -> None:
    global _updater_state, _active_operation
    with _updater_lock:
        _updater_state = NativeUpdaterState(current_version=current_version)
        _active_operation = None


def _extract_safe_zip(zip_bytes_or_path: bytes | Path, destination: Path) -> int:
    """Safely extract a zip archive into destination, rejecting traversal, symlinks, or oversize payloads."""
    destination.mkdir(parents=True, exist_ok=True)
    dest_root = destination.resolve()
    declared_uncompressed = 0
    actual_uncompressed = 0
    file_count = 0

    zf_source = io.BytesIO(zip_bytes_or_path) if isinstance(zip_bytes_or_path, bytes) else zip_bytes_or_path
    with zipfile.ZipFile(zf_source, "r") as zf:
        infos = zf.infolist()
        if not infos or len(infos) > MAX_UPDATE_ENTRIES:
            raise ValueError(f"Update archive has invalid entry count ({len(infos)})")
        for info in infos:
            name = info.filename.replace("\\", "/")
            if (
                not name
                or name.startswith("/")
                or ":" in name
                or ".." in name.split("/")
                or any(ord(ch) < 32 for ch in name)
            ):
                raise ValueError(f"Unsafe entry in update archive: {info.filename!r}")
            # Reject POSIX symlink entries encoded in external_attr
            if ((info.external_attr or 0) >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Symlink entry disallowed in update archive: {info.filename!r}")
            declared_uncompressed += info.file_size
            if declared_uncompressed > MAX_UPDATE_ARCHIVE_BYTES:
                raise ValueError("Update archive exceeds maximum uncompressed size limit")
            target = (dest_root / name).resolve()
            try:
                target.relative_to(dest_root)
            except ValueError as exc:
                raise ValueError(f"Update archive entry escapes destination: {name!r}") from exc
            if info.is_dir() or name.endswith("/"):
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with zf.open(info, "r") as src, open(target, "wb") as dst:
                    while chunk := src.read(65536):
                        actual_uncompressed += len(chunk)
                        if actual_uncompressed > MAX_UPDATE_ARCHIVE_BYTES:
                            raise ValueError("Update archive exceeds maximum uncompressed size limit")
                        dst.write(chunk)
            except Exception:
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            file_count += 1
    return file_count


def _validate_target_version(target_version: str, updates_root: Path) -> tuple[str, Path, Path]:
    """Validate target version before any filesystem modifications or downloads.

    Rejects empty strings, path separators, absolute paths, and dot segments ('..'),
    ensuring that the staged directory and archive paths are strict children of their
    respective roots.
    """
    clean_version = (target_version or "").strip().lstrip("v")
    if not clean_version:
        raise ValueError("target_version cannot be empty")

    # Reject path separators, absolute paths, and dot segments
    if (
        "/" in clean_version
        or "\\" in clean_version
        or ":" in clean_version
        or clean_version in (".", "..")
        or ".." in clean_version
        or clean_version.startswith(".")
        or clean_version.endswith(".")
        or Path(clean_version).is_absolute()
    ):
        raise ValueError(f"Invalid target_version: {target_version!r}")

    # Enforce allowed characters for a release version (alphanumeric, dot, hyphen, plus)
    if not re.match(r"^[0-9A-Za-z]+([0-9A-Za-z._+-]*[0-9A-Za-z]+)?$", clean_version):
        raise ValueError(f"Invalid target_version: {target_version!r}")

    root_resolved = updates_root.resolve()
    staged_parent = (root_resolved / "staged").resolve()
    staged_dir = (staged_parent / clean_version).resolve()

    try:
        rel = staged_dir.relative_to(staged_parent)
        if str(rel) in (".", ""):
            raise ValueError(f"staged_dir cannot be staging root: {staged_dir}")
    except ValueError as exc:
        raise ValueError(f"staged_dir must be a strict child of {staged_parent}: {exc}") from exc

    downloads_dir = (root_resolved / "downloads").resolve()
    archive_path = (downloads_dir / f"ods-windows-desktop-{clean_version}.zip").resolve()
    try:
        rel_archive = archive_path.relative_to(downloads_dir)
        if str(rel_archive) in (".", ""):
            raise ValueError(f"archive_path cannot be downloads root: {archive_path}")
    except ValueError as exc:
        raise ValueError(f"archive_path must be a strict child of {downloads_dir}: {exc}") from exc

    return clean_version, staged_dir, archive_path


async def stage_native_update(
    *,
    target_version: str,
    download_url: str,
    expected_sha256: str,
    current_version: str = "3.0.0",
    changelog_url: str | None = None,
    release_notes: str | None = None,
) -> dict[str, Any]:
    """Download, verify SHA-256, and extract an update package into staging.

    Serialized so overlapping stage/apply requests cannot mix version metadata,
    digests, or staged directories across awaits.
    """
    global _active_operation

    updates_root = get_updates_root()
    clean_version, staged_dir, archive_path = _validate_target_version(target_version, updates_root)

    norm_sha = (expected_sha256 or "").strip().lower()
    if len(norm_sha) != 64 or any(c not in "0123456789abcdef" for c in norm_sha):
        raise ValueError("expected_sha256 must be a 64-character lowercase hex SHA-256 digest")
    if not download_url.startswith("https://"):
        raise ValueError("Update download_url must use https://")

    with _updater_lock:
        if _active_operation is not None:
            raise UpdateTransactionBusyError(
                f"Cannot stage update while another {_active_operation} operation is in progress"
            )
        _active_operation = "staging"
        _updater_state.current_version = current_version
        _updater_state.target_version = clean_version
        _updater_state.download_url = download_url
        _updater_state.expected_sha256 = norm_sha
        _updater_state.changelog_url = changelog_url
        _updater_state.release_notes = release_notes
        _updater_state.staged_dir = None
        _updater_state.status = "downloading"
        _updater_state.progress_percent = 5
        _updater_state.bytes_downloaded = 0
        _updater_state.total_bytes = 0
        _updater_state.error = None
        _updater_state.updated_at = time.time()

    downloads_dir = archive_path.parent
    staged_parent = staged_dir.parent
    downloads_dir.mkdir(parents=True, exist_ok=True)
    staged_parent.mkdir(parents=True, exist_ok=True)

    bytes_downloaded = 0
    total_bytes = 0
    hasher = hashlib.sha256()
    try:
        timeout = httpx.Timeout(connect=10.0, read=120.0, write=15.0, pool=10.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            async with client.stream("GET", download_url) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(f"Update download failed with HTTP {resp.status_code}")
                total_bytes = int(resp.headers.get("content-length") or 0)
                with _updater_lock:
                    _updater_state.total_bytes = total_bytes
                    _updater_state.updated_at = time.time()
                with open(archive_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        if not chunk:
                            continue
                        f.write(chunk)
                        hasher.update(chunk)
                        bytes_downloaded += len(chunk)
                        if bytes_downloaded > MAX_UPDATE_ARCHIVE_BYTES:
                            raise ValueError("Downloaded update archive exceeds size limit")
                        pct = (
                            min(90, max(5, int((bytes_downloaded * 85) / total_bytes) + 5))
                            if total_bytes > 0
                            else 5
                        )
                        with _updater_lock:
                            _updater_state.bytes_downloaded = bytes_downloaded
                            _updater_state.progress_percent = pct
                            _updater_state.updated_at = time.time()

        actual_sha = hasher.hexdigest().lower()
        if actual_sha != norm_sha:
            archive_path.unlink(missing_ok=True)
            raise ValueError(
                f"Update archive SHA-256 mismatch (got {actual_sha}, expected {norm_sha})"
            )

        if staged_dir.exists():
            shutil.rmtree(staged_dir)
        _extract_safe_zip(archive_path, staged_dir)

        # Write version stamp using operation-local metadata before atomic publish
        (staged_dir / ".version").write_text(
            json.dumps(
                {
                    "version": clean_version,
                    "sha256": actual_sha,
                    "stagedAt": int(time.time() * 1000),
                }
            ),
            encoding="utf-8",
        )

        with _updater_lock:
            _updater_state.current_version = current_version
            _updater_state.target_version = clean_version
            _updater_state.download_url = download_url
            _updater_state.expected_sha256 = norm_sha
            _updater_state.changelog_url = changelog_url
            _updater_state.release_notes = release_notes
            _updater_state.bytes_downloaded = bytes_downloaded
            _updater_state.total_bytes = total_bytes
            _updater_state.staged_dir = str(staged_dir)
            _updater_state.status = "staged"
            _updater_state.progress_percent = 100
            _updater_state.error = None
            _updater_state.updated_at = time.time()
            return _updater_state.to_dict()
    except Exception as exc:
        with _updater_lock:
            _updater_state.staged_dir = None
            _updater_state.status = "failed"
            _updater_state.error = str(exc)
            _updater_state.updated_at = time.time()
        raise
    finally:
        with _updater_lock:
            if _active_operation == "staging":
                _active_operation = None


def find_update_executable(directory: Path) -> Path | None:
    """Locate ODS.exe inside an extracted or installed application directory."""
    if not directory.is_dir():
        return None
    for candidate in (directory / "ODS.exe", directory / "bin" / "ODS.exe"):
        if candidate.is_file():
            return candidate
    return None


def is_valid_pe_executable(exe_path: Path) -> bool:
    """Verify that exe_path is a Windows PE executable (MZ header + PE signature)."""
    try:
        if not exe_path.is_file():
            return False
        data = exe_path.read_bytes()
    except OSError:
        return False

    if len(data) < 64 or data[:2] != b"MZ":
        return False

    e_lfanew = int.from_bytes(data[60:64], "little")
    if e_lfanew < 64 or e_lfanew + 4 > len(data):
        return False
    return data[e_lfanew : e_lfanew + 4] == b"PE\x00\x00"


def validate_update_payload(directory: Path) -> bool:
    """Validate that directory contains a real PE ODS.exe binary."""
    exe_path = find_update_executable(directory)
    if exe_path is None:
        return False
    return is_valid_pe_executable(exe_path)


def _default_launch_health_check(exe_path: Path, timeout_seconds: float) -> bool:
    """Run a bounded launch self-check (`ODS.exe --version`) to prove the binary executes."""
    try:
        proc = subprocess.run(
            [str(exe_path), "--version"],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        logger.error("Executable launch health check failed for %s: %s", exe_path, exc)
        return False


def verify_installed_runtime_health(
    target_dir: Path,
    *,
    timeout_seconds: float = DEFAULT_HEALTH_CHECK_TIMEOUT_SECONDS,
    launcher: Callable[[Path, float], bool] | None = None,
    health_probe: Callable[[Path], bool] | None = None,
) -> bool:
    """Verify binary PE validity, version stamp, and bounded runtime health before commit."""
    exe_path = find_update_executable(target_dir)
    if exe_path is None or not is_valid_pe_executable(exe_path):
        logger.error("Post-update verification failed: missing or invalid PE binary in %s", target_dir)
        return False

    version_file = target_dir / ".version"
    if version_file.is_file():
        try:
            data = json.loads(version_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not str(data.get("version") or "").strip():
                logger.error("Post-update verification failed: invalid .version metadata in %s", target_dir)
                return False
        except (OSError, ValueError, TypeError) as exc:
            logger.error("Post-update verification failed reading %s: %s", version_file, exc)
            return False

    run_check = launcher or _default_launch_health_check
    if not run_check(exe_path, timeout_seconds):
        logger.error("Post-update verification failed: runtime launch check failed for %s", exe_path)
        return False

    if health_probe is not None and not health_probe(target_dir):
        logger.error("Post-update verification failed: runtime health probe failed for %s", target_dir)
        return False

    return True


def _update_env_version_transactional(env_path: Path, target_version: str | None) -> None:
    """Atomically update ODS_VERSION in a .env file, preserving owner settings and file modes."""
    if not target_version or not env_path.is_file():
        return
    try:
        content = env_path.read_text(encoding="utf-8")
    except OSError as err:
        logger.error("Failed to read %s: %s; aborting .env version update", env_path, err)
        raise

    lines = content.splitlines()
    updated_lines: list[str] = []
    replaced = False
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key == "ODS_VERSION":
                updated_lines.append(f"ODS_VERSION={target_version}")
                replaced = True
                continue
        updated_lines.append(line)
    if not replaced:
        updated_lines.append(f"ODS_VERSION={target_version}")

    tmp = env_path.with_name(f"{env_path.name}.tmp.{os.getpid()}.{time.time_ns()}")
    try:
        tmp.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
        try:
            shutil.copymode(str(env_path), str(tmp))
        except OSError:
            pass
        os.replace(str(tmp), str(env_path))
    except Exception as err:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        logger.error("Failed to write transactional .env to %s: %s", env_path, err)
        raise


def _remove_path_strict(target: Path) -> None:
    """Remove a directory tree or file strictly, raising OSError on any removal failure."""
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    elif target.exists() or target.is_symlink():
        target.unlink()


def _rollback_partial_apply(
    app_dir: Path,
    backup_dir: Path,
    installed_entries: list[str],
    moved_entries: list[str],
    env_backups: list[tuple[Path, bytes]],
) -> None:
    """Restore moved application entries and original .env bytes without touching preserved owner data."""
    rollback_errors: list[str] = []

    for name in installed_entries:
        target = app_dir / name
        try:
            _remove_path_strict(target)
        except OSError as exc:
            rollback_errors.append(f"failed removing staged entry {target}: {exc}")

    for name in moved_entries:
        src = backup_dir / name
        dst = app_dir / name
        if not src.exists():
            continue
        try:
            if dst.exists() or dst.is_symlink():
                _remove_path_strict(dst)
            shutil.move(str(src), str(dst))
        except OSError as exc:
            rollback_errors.append(f"failed restoring backup entry {dst}: {exc}")

    for env_path, orig_bytes in env_backups:
        try:
            if not env_path.exists() or env_path.read_bytes() != orig_bytes:
                env_path.write_bytes(orig_bytes)
        except OSError as exc:
            rollback_errors.append(f"failed restoring backup bytes for {env_path}: {exc}")

    if rollback_errors:
        raise RuntimeError("; ".join(rollback_errors))


def apply_staged_update(
    app_dir: Path,
    *,
    verify_callback: Callable[[Path], bool] | None = None,
) -> dict[str, Any]:
    """Atomically swap the staged update into app_dir with automatic rollback on failure."""
    global _active_operation

    with _updater_lock:
        if _active_operation is not None:
            raise UpdateTransactionBusyError(
                f"Cannot apply update while another {_active_operation} operation is in progress"
            )
        if _updater_state.status != "staged" or not _updater_state.staged_dir:
            raise RuntimeError("No verified staged update is ready to apply")

        staged_dir = Path(_updater_state.staged_dir)
        snap_target_version = _updater_state.target_version
        snap_expected_sha256 = _updater_state.expected_sha256
        snap_current_version = _updater_state.current_version
        _active_operation = "applying"
        _updater_state.status = "applying"
        _updater_state.updated_at = time.time()

    try:
        try:
            if not staged_dir.is_dir():
                raise RuntimeError(f"Staged update directory does not exist: {staged_dir}")

            version_file = staged_dir / ".version"
            if version_file.is_file():
                try:
                    manifest = json.loads(version_file.read_text(encoding="utf-8"))
                except (OSError, ValueError, TypeError) as exc:
                    raise RuntimeError(f"Unreadable staged version manifest: {exc}") from exc
                if (
                    manifest.get("version") != snap_target_version
                    or (snap_expected_sha256 and manifest.get("sha256") != snap_expected_sha256)
                ):
                    raise RuntimeError(
                        "Staged update manifest mismatch between staged directory, version, and SHA-256"
                    )

            # Validate application payload before touching active directory
            if not validate_update_payload(staged_dir):
                raise RuntimeError("Update payload validation failed: missing or invalid ODS.exe binary")
        except Exception as exc:
            with _updater_lock:
                _updater_state.status = "failed"
                _updater_state.error = str(exc)
                _updater_state.updated_at = time.time()
            if isinstance(exc, RuntimeError):
                raise
            raise RuntimeError(str(exc)) from exc

        app_dir = app_dir.resolve()
        app_dir.mkdir(parents=True, exist_ok=True)
        preserved_names = set(PRESERVED_OWNER_ENTRIES)
        if config.DATA_DIR:
            data_dir_resolved = Path(config.DATA_DIR).resolve()
            if data_dir_resolved != app_dir and _is_subpath(data_dir_resolved, app_dir):
                rel_top = data_dir_resolved.relative_to(app_dir).parts[0].lower()
                preserved_names.add(rel_top)

        updates_root = get_updates_root(app_dir)
        backup_dir = updates_root / f"backup-{snap_current_version}-{int(time.time() * 1000)}"
        moved_entries: list[str] = []
        installed_entries: list[str] = []
        env_backups: list[tuple[Path, bytes]] = []

        try:
            backup_dir.mkdir(parents=True, exist_ok=True)

            # Move only application entries out of app_dir; leave owner data/models/logs/.env untouched
            for entry in list(app_dir.iterdir()):
                if entry.name.lower() in preserved_names:
                    continue
                shutil.move(str(entry), str(backup_dir / entry.name))
                moved_entries.append(entry.name)

            with _updater_lock:
                _updater_state.backup_dir = str(backup_dir)
                _updater_state.updated_at = time.time()

            # Copy application entries from staged_dir into app_dir.
            # Record each attempted destination before copying so partial copies are always cleaned up on failure.
            for entry in list(staged_dir.iterdir()):
                if entry.name.lower() in preserved_names:
                    continue
                dst = app_dir / entry.name
                installed_entries.append(entry.name)
                if entry.is_dir():
                    shutil.copytree(str(entry), str(dst))
                else:
                    shutil.copy2(str(entry), str(dst))

            if verify_callback is not None and not verify_callback(app_dir):
                raise RuntimeError("Post-update health verification failed")

            # Update ODS_VERSION in existing .env files (DATA_DIR/.env and INSTALL_DIR/.env)
            env_candidates: list[Path] = []
            if config.DATA_DIR:
                env_candidates.append((Path(config.DATA_DIR) / ".env").resolve())
            env_candidates.append((app_dir / ".env").resolve())
            seen_envs: set[Path] = set()
            for env_path in env_candidates:
                if env_path in seen_envs or not env_path.is_file():
                    continue
                seen_envs.add(env_path)
                env_backups.append((env_path, env_path.read_bytes()))
                _update_env_version_transactional(env_path, snap_target_version)

            with _updater_lock:
                _updater_state.current_version = snap_target_version or snap_current_version
                _updater_state.status = "applied"
                _updater_state.error = None
                _updater_state.updated_at = time.time()
                return _updater_state.to_dict()
        except Exception as exc:
            try:
                _rollback_partial_apply(app_dir, backup_dir, installed_entries, moved_entries, env_backups)
            except Exception as rb_exc:
                logger.error("Update rollback failed after %s: %s", exc, rb_exc)
                with _updater_lock:
                    _updater_state.status = "failed"
                    _updater_state.error = f"Update failed ({exc}) and rollback failed ({rb_exc})"
                    _updater_state.updated_at = time.time()
                    raise RuntimeError(_updater_state.error) from exc
            with _updater_lock:
                _updater_state.status = "rolled_back"
                _updater_state.error = f"Update failed and was automatically rolled back: {exc}"
                _updater_state.updated_at = time.time()
                raise RuntimeError(_updater_state.error) from exc
    finally:
        with _updater_lock:
            if _active_operation == "applying":
                _active_operation = None
