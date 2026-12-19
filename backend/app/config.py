"""Typed application settings and JSON cost configuration."""

import json
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).resolve().parent / "data"
CONFIG_PATH = DATA_DIR / "cost_config.json"
_DEVELOPMENT_JWT_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Environment-backed settings. Production requires explicit secure secrets and PostgreSQL."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = Field(
        default="development", validation_alias="APP_ENV"
    )
    ever_database_url: str = Field(
        default_factory=lambda: f"sqlite:///{BACKEND_DIR / 'ever.db'}",
        validation_alias=AliasChoices("EVER_DATABASE_URL", "DATABASE_URL"),
    )
    jwt_secret: SecretStr | None = Field(default=None, validation_alias="JWT_SECRET")
    token_minutes: int = Field(
        default=60 * 24, ge=5, le=60 * 24 * 30, validation_alias="TOKEN_MINUTES"
    )
    cors_origins_raw: str = Field(default="", validation_alias="CORS_ORIGINS")
    osrm_url: str = Field(default="https://router.project-osrm.org", validation_alias="OSRM_URL")
    overpass_url: str = Field(
        default="https://overpass-api.de/api/interpreter", validation_alias="OVERPASS_URL"
    )
    nominatim_url: str = Field(
        default="https://nominatim.openstreetmap.org/search", validation_alias="NOMINATIM_URL"
    )
    ingest_user_agent: str = Field(default="EVer/1.0", validation_alias="INGEST_USER_AGENT")
    ocm_api_key: SecretStr | None = Field(default=None, validation_alias="OCM_API_KEY")
    regional_terms_reviewed: bool = Field(default=False, validation_alias="REGIONAL_TERMS_REVIEWED")

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        if self.app_env == "production":
            secret = self.jwt_secret.get_secret_value() if self.jwt_secret else ""
            if len(secret) < 32 or any(
                word in secret.casefold()
                for word in ("change-me", "placeholder", "example", "secret")
            ):
                raise ValueError(
                    "Production requires JWT_SECRET with at least 32 non-placeholder characters."
                )
            if not self.ever_database_url.startswith(("postgresql://", "postgresql+")):
                raise ValueError("Production requires EVER_DATABASE_URL to use PostgreSQL.")
        return self

    @property
    def jwt_signing_key(self) -> str:
        if self.jwt_secret is not None:
            return self.jwt_secret.get_secret_value()
        if self.app_env == "production":
            raise ValueError("JWT_SECRET is required in production.")
        return _DEVELOPMENT_JWT_SECRET

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins_raw.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Backwards-compatible names while modules migrate to the Settings object.
JWT_SECRET = settings.jwt_signing_key
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = settings.token_minutes
FRONTEND_DIST = ROOT / "frontend" / "dist"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(value: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def cors_origins() -> list[str]:
    # Keep this helper responsive to test/client overrides made after import.
    return Settings().cors_origins
