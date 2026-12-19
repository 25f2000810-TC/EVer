"""OSRM distance and route geometry with a persistent, offline cache."""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

import httpx

from ..core.calc import haversine_km, line_geometry

CACHE_PATH = Path(__file__).resolve().parents[1] / "data" / "osrm_cache.json"
_LOCK = threading.RLock()
TIMEOUT_SECONDS = 4.0


def _coord(point):
    return round(float(point[0]), 5), round(float(point[1]), 5)


def _coord_key(point):
    lat, lon = _coord(point)
    return f"{lat:.5f},{lon:.5f}"


def _pair_key(a, b):
    return f"{_coord_key(a)}>{_coord_key(b)}"


def _read():
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"distances": {}, "routes": {}}


def _write(cache):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = CACHE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
    temporary.replace(CACHE_PATH)


def _base_url():
    return os.getenv("OSRM_URL", "https://router.project-osrm.org").rstrip("/")


def _headers():
    return {"User-Agent": os.getenv("INGEST_USER_AGENT", "EVision-Hackathon/0.1 (contact: team@example.com)")}


def cache_populated():
    with _LOCK:
        cache = _read()
        return bool(cache.get("distances") or cache.get("routes"))


def cached_distance_km(a, b):
    """Look up one rounded directed pair without triggering a network request."""
    with _LOCK:
        item = _read().get("distances", {}).get(_pair_key(a, b))
    return float(item["km"]) if item is not None else None


def _coordinates(points):
    return ";".join(f"{float(lon):.5f},{float(lat):.5f}" for lat, lon in points)


def build_distance_matrix(points, circuity_factor=1.3):
    """Return distance km matrix, source matrix and aggregate source label."""
    points = [tuple(map(float, p)) for p in points]
    n = len(points)
    values = [[None] * n for _ in range(n)]
    sources = [[None] * n for _ in range(n)]
    live = None
    if n:
        try:
            response = httpx.get(f"{_base_url()}/table/v1/driving/{_coordinates(points)}",
                                 params={"annotations": "distance"}, headers=_headers(), timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            body = response.json()
            if body.get("code") == "Ok" and len(body.get("distances", [])) == n:
                live = body["distances"]
        except Exception:
            live = None
    with _LOCK:
        cache = _read()
        changed = False
        for i, a in enumerate(points):
            for j, b in enumerate(points):
                if i == j:
                    values[i][j], sources[i][j] = 0.0, "osrm" if live else "cache"
                elif live and live[i][j] is not None:
                    km = float(live[i][j]) / 1000
                    values[i][j], sources[i][j] = km, "osrm"
                    cache.setdefault("distances", {})[_pair_key(a, b)] = {"km": km, "source": "osrm", "cached_at": datetime.now(timezone.utc).isoformat()}
                    changed = True
                else:
                    saved = cache.get("distances", {}).get(_pair_key(a, b))
                    if saved is not None:
                        values[i][j], sources[i][j] = float(saved["km"]), "cache"
                    else:
                        values[i][j] = haversine_km(*a, *b) * float(circuity_factor)
                        sources[i][j] = "estimated"
        if changed:
            _write(cache)
    flat = [sources[i][j] for i in range(n) for j in range(n) if i != j]
    source = "osrm" if flat and all(x == "osrm" for x in flat) else "cache" if flat and all(x in ("osrm", "cache") for x in flat) else "haversine"
    return values, sources, source


def route_geometry(points):
    points = [tuple(map(float, p)) for p in points]
    key = ";".join(_coord_key(p) for p in points)
    if len(points) >= 2:
        try:
            response = httpx.get(f"{_base_url()}/route/v1/driving/{_coordinates(points)}",
                                 params={"overview": "full", "geometries": "geojson"},
                                 headers=_headers(), timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            route = response.json().get("routes", [])[0]
            result = {"geometry": route["geometry"], "distance_km": float(route["distance"]) / 1000}
            with _LOCK:
                cache = _read()
                cache.setdefault("routes", {})[key] = {**result, "source": "osrm", "cached_at": datetime.now(timezone.utc).isoformat()}
                _write(cache)
            return result["geometry"], "osrm", result["distance_km"]
        except Exception:
            pass
    with _LOCK:
        saved = _read().get("routes", {}).get(key)
    if saved:
        return saved["geometry"], "cache", float(saved.get("distance_km", 0)) or None
    return line_geometry(points), "straight_line", None


def osrm_reachable():
    try:
        response = httpx.get(f"{_base_url()}/route/v1/driving/79.98640,23.18150;79.95180,23.16860",
                             params={"overview": "false"}, headers=_headers(), timeout=TIMEOUT_SECONDS)
        return response.status_code == 200 and response.json().get("code") == "Ok"
    except Exception:
        return False


def prewarm(points, circuity_factor=1.3):
    matrix, _, source = build_distance_matrix(points, circuity_factor)
    return sum(1 for i in range(len(matrix)) for j in range(len(matrix)) if i != j and source != "haversine"), source
