import pytest
from pydantic import ValidationError

from app.api import admin
from app.models import User
from app.schemas import LoginRequest, RegisterRequest
from app.security import (
    ApiError,
    check_login_rate_limit,
    clear_login_failures,
    record_login_failure,
)


def test_password_inputs_fit_bcrypt_and_follow_basic_rules():
    with pytest.raises(ValidationError):
        RegisterRequest(full_name="Fleet User", email="fleet@example.com", password="password")
    with pytest.raises(ValidationError):
        LoginRequest(email="fleet@example.com", password="x" * 73)


def test_login_rate_limit_counts_failed_attempts(monkeypatch):
    monkeypatch.setattr("app.security.settings.app_env", "development")
    key = "unit-test-rate-limit"
    clear_login_failures(key)
    for _ in range(5):
        check_login_rate_limit(key)
        record_login_failure(key)
    with pytest.raises(ApiError) as error:
        check_login_rate_limit(key)
    assert error.value.status_code == 429
    assert error.value.code == "RATE_LIMITED"
    clear_login_failures(key)


def test_production_demo_reset_requires_admin_role(monkeypatch):
    monkeypatch.setattr(admin.settings, "app_env", "production")
    user = User(id=123, is_demo=True, role="user")
    with pytest.raises(ApiError) as error:
        admin.admin_reset(user=user, db=None)
    assert error.value.status_code == 403
