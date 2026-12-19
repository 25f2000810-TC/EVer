import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.main import app
from app.schemas import assert_contract_enums

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contract"
FIXTURES_DIR = CONTRACT / "fixtures"
DOC = json.loads((CONTRACT / "openapi.json").read_text(encoding="utf-8"))

FIXTURE_ENDPOINTS = {
    "health.success": ("get", "/api/health", 200),
    "ready.success": ("get", "/api/ready", 200),
    "auth_register.success": ("post", "/api/auth/register", 201),
    "auth_login.success": ("post", "/api/auth/login", 200),
    "auth_me.success": ("get", "/api/auth/me", 200),
    "auth_logout.success": ("post", "/api/auth/logout", 204),
    "profile_get.success": ("get", "/api/profile", 200),
    "profile_put.success": ("put", "/api/profile", 200),
    "vehicles_list.success": ("get", "/api/vehicles", 200),
    "vehicle_create.success": ("post", "/api/vehicles", 201),
    "vehicle_get.success": ("get", "/api/vehicles/{vehicle_id}", 200),
    "vehicle_patch.success": ("patch", "/api/vehicles/{vehicle_id}", 200),
    "vehicle_delete.success": ("delete", "/api/vehicles/{vehicle_id}", 204),
    "catalog_vehicles.success": ("get", "/api/catalog/vehicles", 200),
    "deliveries_list.success": ("get", "/api/deliveries", 200),
    "delivery_create.success": ("post", "/api/deliveries", 201),
    "delivery_delete.success": ("delete", "/api/deliveries/{delivery_id}", 204),
    "stations_list.success": ("get", "/api/stations", 200),
    "station_get.success": ("get", "/api/stations/{station_id}", 200),
    "station_patch.success": ("patch", "/api/stations/{station_id}", 200),
    "geocode.success": ("get", "/api/geocode", 200),
    "analytics_fleet": ("get", "/api/analytics/fleet", 200),
    "analytics_fleet.success": ("get", "/api/analytics/fleet", 200),
    "charging_schedule": ("post", "/api/charging/schedule", 200),
    "charging_schedule_get": ("get", "/api/charging/schedule/{schedule_id}", 200),
    "admin_reset.success": ("post", "/api/admin/reset", 200),
    "admin_ingest.queued": ("post", "/api/admin/ingest", 202),
    "admin_ingest_status.success": ("get", "/api/admin/ingest/status", 200),
    "config_get.success": ("get", "/api/config", 200),
    "config_put.success": ("put", "/api/config", 200),
    "route_recommend_live": ("post", "/api/route/recommend", 200),
    "optimize_compare": ("post", "/api/optimize", 200),
    "optimize_get.success": ("get", "/api/optimize/{optimization_id}", 200),
    "breakeven": ("get", "/api/advisor/breakeven", 200),
    "whatif": ("post", "/api/whatif", 200),
    "scenarios": ("get", "/api/scenarios", 200),
    "manufacturers": ("get", "/api/manufacturers", 200),
    "dealers_list": ("get", "/api/dealers", 200),
    "gov_sources": ("get", "/api/gov-sources", 200),
    "regional_coverage": ("get", "/api/regional/coverage", 200),
}

def _deref(node):
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            name = ref.split("/")[-1]
            return _deref(DOC["components"]["schemas"][name])
        return {key: _deref(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_deref(value) for value in node]
    return node


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def login_headers(client, email="demo@ever.app", password="demo1234"):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_openapi_matches_committed_contract():
    generated = app.openapi()
    assert generated == DOC, "contract/openapi.json is stale; run scripts/export_openapi.py"


def test_contract_enums_match_schemas():
    assert_contract_enums()


def test_every_endpoint_has_one_fixture():
    fixture_files = {path.stem for path in FIXTURES_DIR.glob("*.json")}
    expected = set(FIXTURE_ENDPOINTS)
    assert expected - fixture_files == set(), f"missing fixtures: {sorted(expected - fixture_files)}"
    assert fixture_files - expected == {"route_recommend.success"}, f"unmapped fixtures: {sorted(fixture_files - expected)}"


@pytest.mark.parametrize("stem", sorted(FIXTURE_ENDPOINTS))
def test_fixture_matches_openapi_shape(stem):
    method, path, status = FIXTURE_ENDPOINTS[stem]
    fixture = json.loads((FIXTURES_DIR / f"{stem}.json").read_text(encoding="utf-8"))
    operation = DOC["paths"][path][method]
    response_spec = operation["responses"][str(status)]
    schema = response_spec.get("content", {}).get("application/json", {}).get("schema")
    if schema is None:
        assert fixture is None or status == 204
        return
    validator = Draft202012Validator(_deref(schema))
    errors = sorted(validator.iter_errors(fixture), key=lambda error: list(error.path))
    assert not errors, f"{stem}.json does not match OpenAPI: {[error.message for error in errors[:5]]}"


def test_error_envelope_on_unknown_api_path(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["X-API-Version"] == "1.0"
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert isinstance(body["error"]["request_id"], str)
    nested = Draft202012Validator(_deref({"$ref": "#/components/schemas/ErrorEnvelope"}))
    assert list(nested.iter_errors(body)) == []

def test_root_serves_spa_or_redirects_to_docs(client):
    from app.main import FRONTEND_DIST

    response=client.get("/",follow_redirects=False)
    if (FRONTEND_DIST / "index.html").is_file():
        assert response.status_code==200
        assert "id=\"root\"" in response.text
    else:
        assert response.status_code in (302,307)
        assert response.headers["location"]=="/docs"


def test_error_envelope_on_unauthenticated(client):
    response = client.get("/api/vehicles")
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "UNAUTHENTICATED"
    assert body["error"]["request_id"]


def test_error_envelope_on_validation_error(client):
    headers = login_headers(client)
    response = client.post("/api/vehicles", headers=headers, json={"display_name": "Bad", "category": "two_wheeler",
                                                                  "battery_capacity_kwh": 1, "current_soc_percent": 150,
                                                                  "payload_capacity_kg": 10})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "current_soc_percent" in body["error"]["fields"]


def test_error_envelope_on_not_found_and_conflict(client):
    headers = login_headers(client)
    missing = client.get("/api/vehicles/999999", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"
    bad_login = client.post("/api/auth/login", json={"email": "demo@ever.example.com", "password": "wrongpass1"})
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "UNAUTHENTICATED"


def test_cors_origins_are_read_from_environment(monkeypatch):
    from app.config import cors_origins
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:4173")
    assert cors_origins() == ["http://localhost:5173", "http://127.0.0.1:4173"]


def test_demo_flow_and_reset(client):
    headers = login_headers(client)
    vehicles = client.get("/api/vehicles", headers=headers).json()
    assert vehicles["count"] >= 5
    deliveries = client.get("/api/deliveries", headers=headers).json()
    assert deliveries["count"] >= 5
    health = client.get("/api/health").json()
    assert health["capabilities"]["route_recommend"] is True
    assert health["capabilities"]["fleet_optimize"] is True
    assert health["capabilities"]["breakeven"] is True
    assert health["capabilities"]["whatif"] is True
    assert health["data"]["stations_last_ingested_at"] is None
    assert health["data"]["catalog_last_ingested_at"] is None
    assert client.post("/api/optimize", headers=headers, json={}).status_code == 422
    reset = client.post("/api/admin/reset", headers=headers)
    assert reset.status_code == 200
    assert reset.json()["status"] == "ok"
