"""Local filesystem storage service for uploaded PDFs, reports, and audio files."""

from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LocalStorageService:
    """Stores and retrieves artifacts safely inside the configured UPLOAD_DIR."""

    @property
    def base_dir(self) -> Path:
        root = get_settings().resolved_upload_dir
        root.mkdir(parents=True, exist_ok=True)
        return root

    def resolve_path(self, relative_path: str) -> Path:
        """Resolve a relative storage path inside base_dir, blocking path traversal."""
        if not relative_path or not relative_path.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage file path.",
            )
        base = self.base_dir
        clean_rel = relative_path.lstrip("/\\")
        target = (base / clean_rel).resolve()
        if not target.is_relative_to(base):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage file path.",
            )
        return target

    async def save_bytes(self, relative_path: str, data: bytes) -> Path:
        """Write raw bytes to a unique path inside UPLOAD_DIR."""
        target = self.resolve_path(relative_path)

        def _write() -> Path:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return target

        try:
            return await asyncio.to_thread(_write)
        except OSError as exc:
            logger.exception("Failed writing file to %s", target)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to store file on disk: {exc}",
            ) from exc

    async def save_file(self, relative_path: str, source_path: Path) -> Path:
        """Copy a validated file from disk into UPLOAD_DIR without loading it into RAM."""
        target = self.resolve_path(relative_path)

        def _copy() -> Path:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_path, target)
            return target

        try:
            return await asyncio.to_thread(_copy)
        except OSError as exc:
            logger.exception("Failed copying file to %s", target)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to store uploaded file on disk: {exc}",
            ) from exc

    def get_existing_path(self, relative_path: str) -> Path:
        """Return the resolved local Path if the file exists on disk, else raise 404."""
        target = self.resolve_path(relative_path)
        if not target.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored file not found on disk.",
            )
        return target

    async def read_bytes(self, relative_path: str) -> bytes:
        """Read bytes from an existing file inside UPLOAD_DIR."""
        target = self.get_existing_path(relative_path)
        try:
            return await asyncio.to_thread(target.read_bytes)
        except OSError as exc:
            logger.exception("Failed reading file %s", target)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to read stored file: {exc}",
            ) from exc

    async def delete_file(self, relative_path: str) -> None:
        """Safely delete a stored file if present (idempotent)."""
        try:
            target = self.resolve_path(relative_path)
        except HTTPException:
            return

        def _unlink() -> None:
            if target.is_file():
                target.unlink(missing_ok=True)

        try:
            await asyncio.to_thread(_unlink)
        except OSError as exc:
            logger.warning("Failed deleting local file %s: %s", target, exc)


storage_service = LocalStorageService()
