from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import load_config, save_config
from ..db import get_db
from ..models import Delivery, OptimizationRun, Station, User, Vehicle, VehicleCatalog
from ..schemas import (
    AdminResetResponse, AnalyticsFleetResponse, ConfigModel, ErrorEnvelope, HealthResponse,
    IngestRequest, IngestStatusResponse,
)
from ..security import ApiError, current_user
from ..serializers import dt, pct, rnd
from ..services import seed_all
from ..services.osrm import cache_populated, osrm_reachable

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    stations = db.query(Station).all()
    catalog = db.query(VehicleCatalog).all()
    cfg = load_config()
    return {
        "status": "ok",
        "api_version": "1.0",
        "capabilities": {
            "auth": True,
            "catalog": True,
            "geocode": True,
            "route_recommend": True,
            "fleet_optimize": True,
            "whatif": True,
            "breakeven": True,
            "osrm": bool(cache_populated() or osrm_reachable()),
        },
        "data": {
            "stations_count": len(stations),
            "stations_last_ingested_at": None,
            "catalog_count": len(catalog),
            "catalog_last_ingested_at": None,
        },
        "config_version": str(cfg.get("config_version", "demo-0.1")),
    }


@router.get("/analytics/fleet", response_model=AnalyticsFleetResponse)
def analytics_fleet(user: User = Depends(current_user), db: Session = Depends(get_db)):
    cfg = load_config()
    vehicles = db.query(Vehicle).filter(Vehicle.user_id == user.id).order_by(Vehicle.id).all()
    deliveries = db.query(Delivery).filter(Delivery.user_id == user.id).all()
    soc_values = [float(v.soc) * 100.0 for v in vehicles if v.soc is not None]
    soh_values = [float(v.soh) * 100.0 for v in vehicles if v.soh is not None]
    latest = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.user_id == user.id)
        .order_by(OptimizationRun.id.desc())
        .all()
    )
    fleet = None
    for run in latest:
        snapshot = run.request_snapshot or {}
        if snapshot.get("kind") not in ("optimize", "whatif"):
            continue
        results = (run.result_json or {}).get("results") or {}
        fleet = results.get("evision") or next(iter(results.values()), None)
        if fleet:
            break
    energy_by_vehicle = []
    route_energy = {}
    charge_stops = 0
    swap_stops = 0
    if fleet:
        for route in fleet.get("routes", []):
            route_energy[route["vehicle_id"]] = float(route.get("energy", {}).get("estimated_kwh", 0.0))
            for stop in route.get("charging_stops", []):
                if stop.get("type") == "charge":
                    charge_stops += 1
                elif stop.get("type") == "swap":
                    swap_stops += 1
    for vehicle in vehicles:
        energy_by_vehicle.append({
            "vehicle_id": vehicle.id,
            "display_name": vehicle.display_name,
            "estimated_kwh": rnd(route_energy.get(vehicle.id, 0.0), 3),
        })
    total_stops = charge_stops + swap_stops
    summary = fleet.get("summary") if fleet else None
    assigned = int(summary.get("deliveries_assigned", 0)) if summary else 0
    inr_per_delivery = rnd(float(summary.get("total_inr", 0.0)) / assigned) if summary and assigned > 0 else None
    return {
        "vehicles_count": len(vehicles),
        "deliveries_count": len(deliveries),
        "available_vehicles": sum(1 for v in vehicles if v.availability == "available"),
        "average_soc_percent": rnd(sum(soc_values) / len(soc_values)) if soc_values else None,
        "average_soh_percent": rnd(sum(soh_values) / len(soh_values)) if soh_values else None,
        "energy_by_vehicle": energy_by_vehicle,
        "charging_vs_swap_share": {
            "charge": round(charge_stops / total_stops, 3) if total_stops else 0.0,
            "swap": round(swap_stops / total_stops, 3) if total_stops else 0.0,
        },
        "inr_per_delivery": inr_per_delivery,
        "co2_g": rnd(float(summary.get("co2_g", 0.0))) if summary else 0.0,
        "assumptions_version": str(cfg.get("config_version", "demo-0.1")),
    }


@router.post("/admin/reset", response_model=AdminResetResponse)
def admin_reset(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not user.is_demo:
        raise ApiError(403, "FORBIDDEN", "Demo reset is only available to the demo user.")
    return seed_all(db, reset=True)


@router.post("/admin/ingest", responses={501: {"model": ErrorEnvelope, "description": "Live ingestion is not implemented in this phase."}})
def admin_ingest(payload: IngestRequest, user: User = Depends(current_user)):
    raise ApiError(501, "UPSTREAM_UNAVAILABLE", "Live ingestion is not implemented in this phase; seed JSON data is used.")


@router.get("/admin/ingest/status", responses={501: {"model": ErrorEnvelope, "description": "Ingestion status is not implemented in this phase."}})
def admin_ingest_status(user: User = Depends(current_user)):
    raise ApiError(501, "UPSTREAM_UNAVAILABLE", "Ingestion status is not implemented in this phase; seed JSON data is used.")


def _bump_version(version: str) -> str:
    parts = str(version).rsplit(".", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return f"{parts[0]}.{int(parts[1]) + 1}"
    return f"{version}.1"


@router.get("/config", response_model=ConfigModel)
def get_config(user: User = Depends(current_user)):
    return load_config()


@router.put("/config", response_model=ConfigModel)
def put_config(payload: ConfigModel, user: User = Depends(current_user)):
    current = load_config()
    updates = payload.model_dump()
    current.update(updates)
    current["config_version"] = _bump_version(current.get("config_version", "demo-0.1"))
    save_config(current)
    return current
