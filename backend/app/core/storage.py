import re
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import ExternalServiceUnavailableError

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(file_name: str) -> str:
    base = Path(file_name).name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned[:120] or "document"


def build_document_storage_path(organization_id: UUID, document_id: UUID, file_name: str) -> str:
    safe_name = sanitize_filename(file_name)
    return f"{organization_id}/documents/{document_id}/{uuid4().hex}_{safe_name}"


class DocumentStorageBackend(Protocol):
    def upload_immutable(self, *, path: str, content: bytes, content_type: str) -> str: ...
    def create_signed_download_url(self, *, path: str, expires_in_seconds: int = 300) -> str: ...


def _build_supabase_auth_headers(secret_key: str) -> dict[str, str]:
    """Build Supabase Storage headers supporting both new sb_secret_ keys and legacy service_role JWTs."""
    if secret_key.startswith("sb_secret_"):
        return {"apikey": secret_key}
    return {
        "Authorization": f"Bearer {secret_key}",
        "apikey": secret_key,
    }


class SupabaseStorageClient:
    """Private Supabase Storage REST client using server-side secret credentials."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return self._settings.supabase_storage_configured

    def upload_immutable(self, *, path: str, content: bytes, content_type: str) -> str:
        if not self.is_configured:
            raise ExternalServiceUnavailableError(
                "Supabase Storage is not configured; cannot persist original document."
            )

        base_url = self._settings.SUPABASE_URL.rstrip("/")
        bucket = self._settings.SUPABASE_STORAGE_BUCKET
        endpoint = f"{base_url}/storage/v1/object/{bucket}/{path}"
        headers = {
            **_build_supabase_auth_headers(self._settings.effective_supabase_secret_key),
            "Content-Type": content_type,
            "x-upsert": "false",
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(endpoint, content=content, headers=headers)
            if resp.status_code not in (200, 201):
                raise ExternalServiceUnavailableError(
                    f"Supabase Storage upload failed with status {resp.status_code}."
                )
            return path
        except ExternalServiceUnavailableError:
            raise
        except Exception as exc:
            raise ExternalServiceUnavailableError(
                f"Supabase Storage upload error: {type(exc).__name__}"
            ) from exc

    def create_signed_download_url(self, *, path: str, expires_in_seconds: int = 300) -> str:
        if not self.is_configured:
            raise ExternalServiceUnavailableError(
                "Supabase Storage is not configured; cannot generate signed URL."
            )

        base_url = self._settings.SUPABASE_URL.rstrip("/")
        bucket = self._settings.SUPABASE_STORAGE_BUCKET
        endpoint = f"{base_url}/storage/v1/object/sign/{bucket}/{path}"
        headers = _build_supabase_auth_headers(self._settings.effective_supabase_secret_key)
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(endpoint, json={"expiresIn": expires_in_seconds}, headers=headers)
            if resp.status_code != 200:
                raise ExternalServiceUnavailableError(
                    f"Supabase Storage sign failed with status {resp.status_code}."
                )
            signed_path = resp.json().get("signedURL", "")
            return f"{base_url}/storage/v1{signed_path}" if signed_path.startswith("/") else signed_path
        except ExternalServiceUnavailableError:
            raise
        except Exception as exc:
            raise ExternalServiceUnavailableError(
                f"Supabase Storage sign error: {type(exc).__name__}"
            ) from exc


def get_storage_backend() -> DocumentStorageBackend:
    return SupabaseStorageClient()
