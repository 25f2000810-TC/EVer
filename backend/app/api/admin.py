from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import load_config, save_config
from ..db import get_db
from ..models import ChargingSchedule, Delivery, OptimizationRun, Station, User, Vehicle, VehicleCatalog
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
            "charging_schedule": True,
            "regional_data": True,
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
    from ..core.fleet_analytics import build_analytics
    return build_analytics(user, db)


@router.post("/admin/reset", response_model=AdminResetResponse)
def admin_reset(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not user.is_demo:
        raise ApiError(403, "FORBIDDEN", "Demo reset is only available to the demo user.")
    db.query(ChargingSchedule).filter(ChargingSchedule.user_id == user.id).delete(synchronize_session=False)
    db.commit()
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
