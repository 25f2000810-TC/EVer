from fastapi import APIRouter, Depends
import json
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import DATA_DIR, load_config, save_config, settings
from ..db import get_db
from ..ingestion_jobs import ingestion_status, submit_ingestion
from ..models import ChargingSchedule, Delivery, OptimizationRun, User, Vehicle
from ..schemas import (
    AdminResetResponse,
    AnalyticsFleetResponse,
    ConfigModel,
    ErrorEnvelope,
    HealthResponse,
    IngestJobOut,
    IngestRequest,
    IngestStatusResponse,
    ReadinessResponse,
)
from ..security import ApiError, current_user
from ..serializers import dt, pct, rnd
from ..services import seed_all
from ..services_data import DEMO_EMAIL
from ..services.osrm import cache_populated

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health():
    station_seed = json.loads((DATA_DIR / "stations_seed.json").read_text(encoding="utf-8"))
    catalog_seed = json.loads((DATA_DIR / "ev_catalog.json").read_text(encoding="utf-8"))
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
            "osrm": bool(cache_populated()),
            "charging_schedule": True,
            "regional_data": True,
        },
        "data": {
            "stations_count": len(station_seed),
            "stations_last_ingested_at": None,
            "catalog_count": len(catalog_seed),
            "catalog_last_ingested_at": None,
        },
        "config_version": str(cfg.get("config_version", "demo-0.1")),
    }


@router.get("/ready", response_model=ReadinessResponse, responses={503: {"model": ErrorEnvelope}})
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise ApiError(503, "UPSTREAM_UNAVAILABLE", "Database is unavailable.")
    return {"status": "ready", "database": "ok"}


@router.get("/analytics/fleet", response_model=AnalyticsFleetResponse)
def analytics_fleet(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..core.fleet_analytics import build_analytics
    return build_analytics(user, db)


@router.post(
    "/admin/reset",
    response_model=AdminResetResponse,
    responses={403: {"model": ErrorEnvelope}},
)
def admin_reset(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if settings.app_env == "production" and user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Demo reset requires an admin account in production.")
    if not user.is_demo and user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Demo reset is only available to the demo user or an admin.")
    demo_user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if demo_user is not None:
        db.query(ChargingSchedule).filter(
            ChargingSchedule.user_id == demo_user.id
        ).delete(synchronize_session=False)
    db.commit()
    return seed_all(db, reset=True)


@router.post(
    "/admin/ingest",
    status_code=202,
    response_model=IngestJobOut,
    responses={
        403: {"model": ErrorEnvelope},
        429: {"model": ErrorEnvelope},
    },
)
def admin_ingest(
    payload: IngestRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _require_admin_in_production(user)
    region = payload.region.model_dump()
    return submit_ingestion(db, user.id, payload.sources, region)


@router.get(
    "/admin/ingest/status",
    response_model=IngestStatusResponse,
    responses={
        403: {"model": ErrorEnvelope},
    },
)
def admin_ingest_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    _require_admin_in_production(user)
    return ingestion_status(db)


def _require_admin_in_production(user: User) -> None:
    if settings.app_env == "production" and user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "This endpoint requires an admin account in production.")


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
