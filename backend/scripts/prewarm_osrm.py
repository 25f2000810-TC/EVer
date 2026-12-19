"""Populate OSRM distance and ordered-route geometry caches for demo scenarios."""
import json
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def _points_from_stops(stops):
    return [(float(stop["latitude"]), float(stop["longitude"])) for stop in stops]


def _prewarm_scenario_routes():
    """Run A–C against an isolated demo DB and cache each returned stop order."""
    old_db_url = os.environ.get("EVISION_DATABASE_URL")
    with tempfile.TemporaryDirectory(prefix="evision-osrm-prewarm-") as temp_dir:
        db_path = (Path(temp_dir) / "prewarm.sqlite3").resolve().as_posix()
        os.environ["EVISION_DATABASE_URL"] = f"sqlite:///{db_path}"
        try:
            from fastapi.testclient import TestClient
            from app.main import app
            from app.services.osrm import route_geometry

            geometry_count = 0
            geometry_sources = {"osrm": 0, "cache": 0, "straight_line": 0}

            def remember(points):
                nonlocal geometry_count
                if len(points) < 2:
                    return
                _, source, _ = route_geometry(points)
                geometry_sources[source] = geometry_sources.get(source, 0) + 1
                geometry_count += source in ("osrm", "cache")

            with TestClient(app) as client:
                login = client.post("/api/auth/login", json={"email": "demo@evision.app", "password": "demo1234"})
                if login.status_code != 200:
                    return 0, geometry_sources, "could not initialize isolated demo account"
                headers = {"Authorization": "Bearer " + login.json()["access_token"]}
                client.post("/api/admin/reset", headers=headers)
                scenario_response = client.get("/api/scenarios", headers=headers)
                if scenario_response.status_code != 200:
                    return 0, geometry_sources, "scenario API unavailable"
                scenarios = {row["id"]: row for row in scenario_response.json()["items"]}

                # A is the seeded Standard/EVision fleet run. B repeats the run
                # after applying its documented station outage.
                for scenario_id in ("A", "B"):
                    scenario = scenarios.get(scenario_id)
                    if not scenario:
                        continue
                    if scenario_id == "B":
                        client.patch(f"/api/stations/{scenario['station_id']}", headers=headers,
                                     json={"availability": "unavailable"})
                    result = client.post("/api/optimize", headers=headers, json=scenario["optimize_request"])
                    if result.status_code != 200:
                        continue
                    for fleet in result.json().get("results", {}).values():
                        for route in fleet.get("routes", []):
                            remember(_points_from_stops(route.get("stops", [])))

                # C is a single route; insert any returned charging/swap points
                # between its origin and destination in the returned order.
                scenario = scenarios.get("C")
                if scenario:
                    request = scenario.get("route_request", {})
                    result = client.post("/api/route/recommend", headers=headers, json=request)
                    if result.status_code == 200:
                        body = result.json()
                        origin = request.get("origin")
                        destination = request.get("destination")
                        stops = sorted(body.get("charging_stops", []), key=lambda row: (row.get("soc_arrival_percent") or 0))
                        ordered = [origin] + stops + [destination]
                        remember(_points_from_stops(ordered))

                # D is a per-kilometer cost curve and produces no route stop
                # list. Its seeded-depot round trips are useful demo geometry
                # when users open the break-even preset.
                depot = (23.1815, 79.9864)
                seed_file = Path(__file__).resolve().parents[1] / "app" / "data" / "deliveries_seed.json"
                for delivery in json.loads(seed_file.read_text(encoding="utf-8")):
                    destination = (float(delivery["dest_lat"]), float(delivery["dest_lon"]))
                    remember([depot, destination, depot])
            return geometry_count, geometry_sources, None
        finally:
            try:
                from app.db import engine
                engine.dispose()
            except ImportError:
                pass
            if old_db_url is None:
                os.environ.pop("EVISION_DATABASE_URL", None)
            else:
                os.environ["EVISION_DATABASE_URL"] = old_db_url


def _run():
    data = Path(__file__).resolve().parents[1] / "app" / "data"
    points = [(23.1815, 79.9864)]
    for filename in ("deliveries_seed.json", "stations_seed.json"):
        for row in json.loads((data / filename).read_text(encoding="utf-8")):
            lat = row.get("dest_lat", row.get("latitude"))
            lon = row.get("dest_lon", row.get("longitude"))
            points.append((lat, lon))
    from app.services import GEOCODE_SEED
    points.extend((p["latitude"], p["longitude"]) for p in GEOCODE_SEED)
    points.append((23.66, 80.06462))  # Scenario C: Bahoriband
    points = list(dict.fromkeys((float(a), float(b)) for a, b in points))

    from app.config import load_config
    from app.services.osrm import prewarm
    count, source = prewarm(points, load_config().get("circuity_factor", 1.3))
    print(f"Distance prewarm: {count} directed pairs across {len(points)} points (source={source}).")
    if source == "haversine":
        print("OSRM unavailable; distance pairs use the runtime fallback until this script runs online.")

    geometry_count, geometry_sources, error = _prewarm_scenario_routes()
    print(f"Ordered route geometry: {geometry_count} cached/live routes; sources={geometry_sources}.")
    if error:
        print(f"Scenario route prewarm skipped: {error}.")
    elif geometry_sources.get("straight_line", 0):
        print("OSRM unavailable for some routes; straight-line fallbacks were returned and are not stored as road geometry.")
    return 0


def main():
    # Set before importing any app modules so prewarming never touches the
    # developer's normal database.
    old_db_url = os.environ.get("EVISION_DATABASE_URL")
    with tempfile.TemporaryDirectory(prefix="evision-osrm-main-") as temp_dir:
        db_path = (Path(temp_dir) / "prewarm.sqlite3").resolve().as_posix()
        os.environ["EVISION_DATABASE_URL"] = f"sqlite:///{db_path}"
        try:
            return _run()
        finally:
            if old_db_url is None:
                os.environ.pop("EVISION_DATABASE_URL", None)
            else:
                os.environ["EVISION_DATABASE_URL"] = old_db_url


if __name__ == "__main__":
    raise SystemExit(main())
