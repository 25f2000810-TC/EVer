import pytest
from pydantic import SecretStr, ValidationError

from app.config import Settings


def test_development_settings_generate_non_default_signing_key():
    settings = Settings(
        _env_file=None,
        app_env="development",
        ever_database_url="sqlite:///./dev.db",
        jwt_secret=None,
    )
    assert len(settings.jwt_signing_key) >= 32
    assert settings.jwt_signing_key != "dev-only-ever-secret-change-me"


def test_production_rejects_missing_or_weak_secret():
    with pytest.raises(ValidationError):
        Settings(app_env="production", ever_database_url="postgresql://user:pass@localhost/ever")

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            ever_database_url="postgresql://user:pass@localhost/ever",
            jwt_secret=SecretStr("change-this-before-running"),
        )


def test_production_requires_postgresql():
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            ever_database_url="sqlite:///./ever.db",
            jwt_secret=SecretStr("s" * 48),
        )
