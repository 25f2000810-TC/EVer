import json
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))

TMP_DB = Path(tempfile.gettempdir()) / f"ever_fixture_capture_{os.getpid()}.db"
if TMP_DB.exists():
    TMP_DB.unlink()
os.environ["EVER_DATABASE_URL"] = f"sqlite:///{TMP_DB.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import CONFIG_PATH, load_config  # noqa: E402
from app.main import app  # noqa: E402

FIXTURES_DIR = ROOT / "contract" / "fixtures"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def save_fixture(name: str, response, expected_status: int):
    if response.status_code != expected_status:
        raise RuntimeError(f"{name}: expected {expected_status}, got {response.status_code}: {response.text}")
    body = response.json() if response.content else None
    (FIXTURES_DIR / f"{name}.json").write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {name}.json ({response.status_code})")


def main():
    config_backup = CONFIG_PATH.read_text(encoding="utf-8")
    try:
        with TestClient(app) as client:
            # Keep the two existing root fixtures untouched; phase fixtures below are
            # captured from actual implemented endpoint responses.
            save_fixture("ready.success", client.get("/api/ready"), 200)

            register = client.post("/api/auth/register", json={
                "full_name": "Fixture User",
                "email": "fixture.user@example.com",
                "password": "fixturepass1",
            })
            save_fixture("auth_register.success", register, 201)

            login = client.post("/api/auth/login", json={"email": "fixture.user@example.com", "password": "fixturepass1"})
            save_fixture("auth_login.success", login, 200)
            fixture_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            save_fixture("auth_me.success", client.get("/api/auth/me", headers=fixture_headers), 200)
            save_fixture("auth_logout.success", client.post("/api/auth/logout", headers=fixture_headers), 204)

            demo_login = client.post("/api/auth/login", json={"email": "demo@ever.app", "password": "demo1234"})
            headers = {"Authorization": f"Bearer {demo_login.json()['access_token']}"}
            save_fixture("admin_reset.success", client.post("/api/admin/reset", headers=headers), 200)
            save_fixture("scenarios", client.get("/api/scenarios", headers=headers), 200)
            demo_vehicles = client.get("/api/vehicles", headers=headers).json()["items"]
            save_fixture("breakeven", client.get("/api/advisor/breakeven", headers=headers,
                        params={"vehicle_id": demo_vehicles[0]["id"], "km_min": 40, "km_max": 200}), 200)

            save_fixture("profile_get.success", client.get("/api/profile", headers=headers), 200)
            save_fixture("profile_put.success", client.put("/api/profile", headers=headers, json={"city": "Jabalpur"}), 200)

            save_fixture("vehicles_list.success", client.get("/api/vehicles", headers=headers), 200)
            created_vehicle = client.post("/api/vehicles", headers=headers, json={
                "display_name": "Fixture EV",
                "category": "two_wheeler",
                "subtype": "scooter",
                "battery_capacity_kwh": 3.0,
                "current_soc_percent": 70,
                "soh_percent": 90,
                "payload_capacity_kg": 80,
                "charging_method": "plug_in",
                "connector_type": "type2",
                "charging_power_kw": 1.5,
                "availability": "available",
            })
            save_fixture("vehicle_create.success", created_vehicle, 201)
            vehicle_id = created_vehicle.json()["id"]
            save_fixture("vehicle_get.success", client.get(f"/api/vehicles/{vehicle_id}", headers=headers), 200)
            save_fixture("vehicle_patch.success", client.patch(f"/api/vehicles/{vehicle_id}", headers=headers, json={"soh_percent": 88}), 200)
            save_fixture("vehicle_delete.success", client.delete(f"/api/vehicles/{vehicle_id}", headers=headers), 204)

            save_fixture("catalog_vehicles.success", client.get("/api/catalog/vehicles"), 200)

            save_fixture("deliveries_list.success", client.get("/api/deliveries", headers=headers), 200)
            created_delivery = client.post("/api/deliveries", headers=headers, json={
                "destination": {"latitude": 23.1950, "longitude": 79.9900, "label": "Fixture Stop"},
                "payload_kg": 20,
                "priority": "normal",
                "deadline_at": None,
                "service_minutes": 3,
            })
            save_fixture("delivery_create.success", created_delivery, 201)
            delivery_id = created_delivery.json()["id"]
            save_fixture("delivery_delete.success", client.delete(f"/api/deliveries/{delivery_id}", headers=headers), 204)

            save_fixture("stations_list.success", client.get("/api/stations"), 200)
            save_fixture("station_get.success", client.get("/api/stations/seed-001"), 200)
            save_fixture("station_patch.success", client.patch("/api/stations/seed-003", headers=headers, json={"availability": "unavailable"}), 200)

            save_fixture("geocode.success", client.get("/api/geocode", params={"q": "Jabalpur Railway Station"}), 200)

            # Capture an advisor-bearing route using scenario C and the reset seed.
            scenario_c=next(item for item in client.get("/api/scenarios",headers=headers).json()["items"] if item["id"]=="C")
            save_fixture("route_recommend_live", client.post("/api/route/recommend", headers=headers, json=scenario_c["route_request"]), 200)
            demo_deliveries = client.get("/api/deliveries", headers=headers).json()["items"]
            optimized = client.post("/api/optimize", headers=headers, json={
                "depot": {"latitude": 23.1815, "longitude": 79.9864, "label": "Demo Depot"},
                "delivery_ids": [d["id"] for d in demo_deliveries], "mode": "compare",
                "objective": "balanced", "reserve_soc_percent": None,
                "allow_charging_stops": True, "shift_start_at": None, "max_solve_seconds": 8,
            })
            save_fixture("optimize_compare", optimized, 200)
            save_fixture("optimize_get.success", client.get(f"/api/optimize/{optimized.json()['optimization_id']}", headers=headers), 200)
            scenario_e=next(item for item in client.get("/api/scenarios",headers=headers).json()["items"] if item["id"]=="E")
            schedule=client.post("/api/charging/schedule",headers=headers,json=scenario_e["charging_schedule_request"])
            save_fixture("charging_schedule",schedule,200)
            save_fixture("charging_schedule_get",client.get(f"/api/charging/schedule/{schedule.json()['schedule_id']}",headers=headers),200)
            analytics=client.get("/api/analytics/fleet",headers=headers)
            save_fixture("analytics_fleet",analytics,200)
            save_fixture("analytics_fleet.success",analytics,200)
            save_fixture("whatif", client.post("/api/whatif", headers=headers, json={
                "base_optimization_id": optimized.json()["optimization_id"],
                "mutations": [{"type":"scale_payload","factor":1.05}],
            }), 200)

            save_fixture("admin_reset.success", client.post("/api/admin/reset", headers=headers), 200)

            ingest = client.post(
                "/api/admin/ingest",
                headers=headers,
                json={"sources": ["regional_json"], "region": {"city": "Jabalpur"}},
            )
            save_fixture("admin_ingest.queued", ingest, 202)

            save_fixture(
                "admin_ingest_status.success",
                client.get("/api/admin/ingest/status", headers=headers),
                200,
            )

            save_fixture("config_get.success", client.get("/api/config", headers=headers), 200)
            save_fixture("config_put.success", client.put("/api/config", headers=headers, json=load_config()), 200)
    finally:
        CONFIG_PATH.write_text(config_backup, encoding="utf-8")
        try:
            if TMP_DB.exists():
                TMP_DB.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
