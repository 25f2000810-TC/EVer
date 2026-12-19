"""Populate the OSRM distance cache for all demo and scenario places."""
import json
from pathlib import Path

from app.services import DEFAULT_DEPOT, GEOCODE_SEED
from app.services.osrm import prewarm
from app.config import load_config


def main():
    data = Path(__file__).resolve().parents[1] / "app" / "data"
    points = [(DEFAULT_DEPOT["latitude"], DEFAULT_DEPOT["longitude"])]
    for filename in ("deliveries_seed.json", "stations_seed.json"):
        for row in json.loads((data / filename).read_text(encoding="utf-8")):
            lat = row.get("dest_lat", row.get("latitude"))
            lon = row.get("dest_lon", row.get("longitude"))
            points.append((lat, lon))
    points.extend((p["latitude"], p["longitude"]) for p in GEOCODE_SEED)
    points.append((23.66, 80.06462))  # Scenario C: Bahoriband
    points = list(dict.fromkeys((float(a), float(b)) for a, b in points))
    count, source = prewarm(points, load_config().get("circuity_factor", 1.3))
    if source == "haversine":
        print(f"OSRM unreachable; no OSRM pairs cached across {len(points)} points. Run this script on a networked PC.")
        return 0
    print(f"Prewarmed {count} directed distance pairs across {len(points)} points (source={source}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

