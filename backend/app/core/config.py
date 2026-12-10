import json
from functools import lru_cache
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Typed server-side configuration loaded from environment or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CareOps AI API"
    APP_ENV: str = "development"

    DATABASE_URL: str = ""
    MIGRATION_DATABASE_URL: str = ""

    SUPABASE_URL: str = "https://example.supabase.co"
    SUPABASE_JWKS_URL: str = ""
    SUPABASE_SECRET_KEY: str = ""
    # Legacy fallbacks preserved for backward compatibility
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    SUPABASE_STORAGE_BUCKET: str = "careops"
    SUPABASE_JWKS_CACHE_TTL_SECONDS: int = 300
    JWT_LEEWAY_SECONDS: int = 10

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    ORGANIZATION_TIMEZONE: str = "UTC"
    PROVISIONAL_HOLD_MINUTES: int = 15
    MAX_DOCUMENT_BYTES: int = 10 * 1024 * 1024

    CORS_ORIGINS: Annotated[List[str], NoDecode] = ["http://localhost:3000"]
    CORS_ORIGIN_REGEX: str = ""

    @property
    def cors_origin_regex_or_none(self) -> str | None:
        cleaned = self.CORS_ORIGIN_REGEX.strip()
        return cleaned or None

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.startswith("["):
                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in cleaned.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return ["http://localhost:3000"]

    @property
    def effective_migration_url(self) -> str:
        return self.MIGRATION_DATABASE_URL.strip() or self.DATABASE_URL

    @property
    def supabase_issuer(self) -> str:
        return f"{self.SUPABASE_URL.rstrip('/')}/auth/v1"

    @property
    def supabase_jwks_url(self) -> str:
        explicit = self.SUPABASE_JWKS_URL.strip()
        if explicit and "your-project-ref" not in explicit:
            return explicit
        return f"{self.supabase_issuer}/.well-known/jwks.json"

    @property
    def effective_supabase_secret_key(self) -> str:
        for candidate in (self.SUPABASE_SECRET_KEY, self.SUPABASE_SERVICE_ROLE_KEY):
            cleaned = candidate.strip()
            if cleaned and cleaned not in (
                "your-supabase-secret-key",
                "your-supabase-service-role-key",
            ):
                return cleaned
        return ""

    @property
    def gemini_configured(self) -> bool:
        key = self.GEMINI_API_KEY.strip()
        return bool(key and key != "your-gemini-api-key")

    @property
    def supabase_storage_configured(self) -> bool:
        url = self.SUPABASE_URL.strip()
        return bool(
            url
            and "example.supabase.co" not in url
            and "your-project-ref" not in url
            and self.effective_supabase_secret_key
        )

    def validate_production_runtime(self) -> None:
        """Fail closed when a production process is missing a critical dependency."""
        if self.APP_ENV.strip().lower() != "production":
            return

        errors: list[str] = []
        supabase_url = self.SUPABASE_URL.strip()
        if not supabase_url.startswith("https://") or "example.supabase.co" in supabase_url:
            errors.append("SUPABASE_URL must be a real HTTPS Supabase project URL")
        if not self.effective_supabase_secret_key:
            errors.append("SUPABASE_SECRET_KEY (or legacy SUPABASE_SERVICE_ROLE_KEY) must be set")
        if not self.gemini_configured:
            errors.append("GEMINI_API_KEY must be set")
        if not self.supabase_storage_configured:
            errors.append("private Supabase Storage credentials must be configured")
        if not self.CORS_ORIGINS:
            errors.append("CORS_ORIGINS must contain at least one explicit origin")
        elif any(origin == "*" for origin in self.CORS_ORIGINS):
            errors.append("CORS_ORIGINS must not contain '*' when credentials are enabled")
        elif any(not origin.startswith("https://") for origin in self.CORS_ORIGINS):
            errors.append("production CORS_ORIGINS must use HTTPS origins")
        regex = self.CORS_ORIGIN_REGEX.strip()
        if regex and not regex.startswith("^https://"):
            errors.append("production CORS_ORIGIN_REGEX must be anchored to HTTPS origins")

        if errors:
            raise ValueError("Production configuration is incomplete: " + "; ".join(errors))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
