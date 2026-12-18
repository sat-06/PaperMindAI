"""S3-compatible object storage service (Cloudflare R2 / AWS S3).

Never silently falls back to local disk in production.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ObjectStorageService:
    """Wrapper around Cloudflare R2 / S3-compatible object storage."""

    def __init__(self) -> None:
        self._client: Any | None = None
        # Only used when STORAGE_PROVIDER == "memory" in test/dev environments
        self._memory_store: dict[str, tuple[bytes, str]] = {}

    def _ensure_configured(self) -> None:
        settings = get_settings()
        if settings.STORAGE_PROVIDER == "memory":
            if settings.ENVIRONMENT == "production":
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="In-memory storage is forbidden in production.",
                )
            return

        missing = [
            name
            for name, val in [
                ("STORAGE_ENDPOINT", settings.STORAGE_ENDPOINT),
                ("STORAGE_ACCESS_KEY", settings.STORAGE_ACCESS_KEY),
                ("STORAGE_SECRET_KEY", settings.STORAGE_SECRET_KEY),
                ("STORAGE_BUCKET", settings.STORAGE_BUCKET),
            ]
            if not val
        ]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Object storage ({settings.STORAGE_PROVIDER}) is not configured. "
                    f"Missing: {', '.join(missing)}"
                ),
            )

    def _get_s3_client(self):
        self._ensure_configured()
        settings = get_settings()
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=settings.STORAGE_ENDPOINT,
                aws_access_key_id=settings.STORAGE_ACCESS_KEY,
                aws_secret_access_key=settings.STORAGE_SECRET_KEY,
                region_name=settings.STORAGE_REGION,
                config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
            )
        return self._client

    async def upload_bytes(self, key: str, data: bytes, content_type: str) -> None:
        """Upload raw bytes to object storage."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            self._memory_store[key] = (data, content_type)
            return

        def _put() -> None:
            client = self._get_s3_client()
            client.put_object(
                Bucket=settings.STORAGE_BUCKET,
                Key=key,
                Body=data,
                ContentType=content_type,
            )

        try:
            await asyncio.to_thread(_put)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed uploading %s to object storage", key)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Object storage upload failed: {exc}",
            ) from exc

    async def upload_file(self, key: str, file_path: Path, content_type: str) -> None:
        """Stream a file from disk into object storage without holding it all in RAM."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            self._memory_store[key] = (file_path.read_bytes(), content_type)
            return

        def _put_file() -> None:
            client = self._get_s3_client()
            with open(file_path, "rb") as f:
                client.upload_fileobj(
                    f,
                    settings.STORAGE_BUCKET,
                    key,
                    ExtraArgs={"ContentType": content_type},
                )

        try:
            await asyncio.to_thread(_put_file)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed streaming file %s to object storage", key)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Object storage file upload failed: {exc}",
            ) from exc

    async def download_bytes(self, key: str) -> tuple[bytes, str]:
        """Download an object's bytes and content type."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            item = self._memory_store.get(key)
            if item is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Stored object not found.",
                )
            return item

        def _get() -> tuple[bytes, str]:
            client = self._get_s3_client()
            resp = client.get_object(Bucket=settings.STORAGE_BUCKET, Key=key)
            body = resp["Body"].read()
            ctype = resp.get("ContentType", "application/octet-stream")
            return body, ctype

        try:
            return await asyncio.to_thread(_get)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"NoSuchKey", "404"}:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Stored object not found.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Object storage download failed: {exc}",
            ) from exc
        except BotoCoreError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Object storage download failed: {exc}",
            ) from exc

    async def download_to_temp_file(self, key: str, suffix: str = ".pdf") -> Path:
        """Stream an object to a temporary file on disk and return its Path."""
        settings = get_settings()
        self._ensure_configured()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp_path = Path(tmp.name)
        tmp.close()

        if settings.STORAGE_PROVIDER == "memory":
            item = self._memory_store.get(key)
            if item is None:
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Stored object not found.",
                )
            tmp_path.write_bytes(item[0])
            return tmp_path

        def _download_file() -> None:
            client = self._get_s3_client()
            client.download_file(settings.STORAGE_BUCKET, key, str(tmp_path))

        try:
            await asyncio.to_thread(_download_file)
            return tmp_path
        except (BotoCoreError, ClientError) as exc:
            tmp_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Object storage temp download failed: {exc}",
            ) from exc

    async def delete_object(self, key: str) -> None:
        """Delete an object from storage (idempotent)."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            self._memory_store.pop(key, None)
            return

        def _del() -> None:
            client = self._get_s3_client()
            client.delete_object(Bucket=settings.STORAGE_BUCKET, Key=key)

        try:
            await asyncio.to_thread(_del)
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Failed deleting object %s: %s", key, exc)

    async def head_object(self, key: str) -> dict[str, Any]:
        """Fetch metadata for an object."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            item = self._memory_store.get(key)
            if item is None:
                raise HTTPException(status_code=404, detail="Stored object not found.")
            return {"content_length": len(item[0]), "content_type": item[1]}

        def _head() -> dict[str, Any]:
            client = self._get_s3_client()
            resp = client.head_object(Bucket=settings.STORAGE_BUCKET, Key=key)
            return {
                "content_length": resp.get("ContentLength", 0),
                "content_type": resp.get("ContentType", "application/octet-stream"),
            }

        try:
            return await asyncio.to_thread(_head)
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(status_code=404, detail="Stored object not found.") from exc

    async def generate_presigned_url(self, key: str) -> str | None:
        """Generate a short-lived presigned GET URL when using R2/S3."""
        settings = get_settings()
        self._ensure_configured()
        if settings.STORAGE_PROVIDER == "memory":
            return None

        def _presign() -> str:
            client = self._get_s3_client()
            return client.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.STORAGE_BUCKET, "Key": key},
                ExpiresIn=settings.PRESIGNED_URL_EXPIRE_SECONDS,
            )

        try:
            return await asyncio.to_thread(_presign)
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Failed generating presigned URL for %s: %s", key, exc)
            return None


storage_service = ObjectStorageService()
