from datetime import datetime, timezone
from datetime import timedelta
from collections import defaultdict
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.calc import haversine_km
from ..db import get_db
from ..models import Station, StationReport, StationVerification, User, Vehicle, VehicleCatalog
from ..schemas import (
    CatalogListOut, GeocodeResponse, StationListOut, StationOut, StationOverrideOut,
    StationPatch, StationReportCreate, StationReportOut, StationVerificationCreate,
)
from ..config import load_config, settings
from ..security import ApiError, current_user
from ..serializers import dt, to_catalog, to_station
from ..services import geocode_search

router = APIRouter()


def _trust(station, db):
    from ..core.station_trust import station_trust
    reports = db.query(StationReport).filter(StationReport.station_id == station.id).all()
    verifications = db.query(StationVerification).filter(StationVerification.station_id == station.id).all()
    return station_trust(station, reports, verifications, load_config())


def _station_out(station, db, trust=None):
    return {**to_station(station), **(trust or _trust(station, db))}


@router.get("/catalog/vehicles", response_model=CatalogListOut)
def list_catalog(
    manufacturer: str | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
    segment: str | None = Query(default=None),
    state_available: str | None = Query(default=None),
    verified: bool | None = Query(default=None),
    min_range_km: float | None = Query(default=None, ge=0),
    min_battery_kwh: float | None = Query(default=None, ge=0),
    sort: str | None = Query(default=None, pattern="^(range|battery|manufacturer)$"),
    db: Session = Depends(get_db),
):
    rows = db.query(VehicleCatalog).order_by(VehicleCatalog.id).all()
    items = []
    for row in rows:
        item = to_catalog(row)
        if manufacturer and (item["manufacturer"] or "").lower() != manufacturer.lower():
            continue
        if category and item["category"] != category:
            continue
        if segment and (getattr(row, "segment", None) or row.category) != segment:
            continue
        if state_available and state_available not in (getattr(row, "state_available", None) or []):
            continue
        if verified is not None and item["verified"] is not verified:
            continue
        if min_range_km is not None and (item["certified_range_km"] is None or item["certified_range_km"] < min_range_km):
            continue
        if min_battery_kwh is not None and item["battery_capacity_kwh"] < min_battery_kwh:
            continue
        if q:
            needle = q.lower()
            haystack = f"{item['manufacturer']} {item['model']} {item['variant'] or ''}".lower()
            if needle not in haystack:
                continue
        items.append(item)
    if sort == "range":
        items.sort(key=lambda item: (item["certified_range_km"] is None, -(item["certified_range_km"] or 0)))
    elif sort == "battery":
        items.sort(key=lambda item: -item["battery_capacity_kwh"])
    elif sort == "manufacturer":
        items.sort(key=lambda item: (item["manufacturer"].casefold(), item["model"].casefold()))
    return {"items": items, "count": len(items)}


@router.get("/stations", response_model=StationListOut)
def list_stations(
    lat: float | None = Query(default=None),
    lon: float | None = Query(default=None),
    radius_km: float | None = Query(default=None, gt=0),
    type: str | None = Query(default=None),
    connector: str | None = Query(default=None),
    min_confidence: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    state: str | None = Query(default=None),
    city: str | None = Query(default=None),
    operator: str | None = Query(default=None),
    charging_type: str | None = Query(default=None, pattern="^(ac|dc|swap)$"),
    min_power_kw: float | None = Query(default=None, ge=0),
    connectors_min: int | None = Query(default=None, ge=0),
    access: str | None = Query(default=None, pattern="^(public|restricted|unknown)$"),
    compatible_with_vehicle_id: int | None = Query(default=None, ge=1),
    trust_status: str | None = Query(default=None, pattern="^(VERIFIED_OPERATIONAL|UNVERIFIED|REPORTED_OUT_OF_SERVICE|REPORTED_NON_EXISTENT|TEMPORARILY_CLOSED)$"),
    min_trust_score: float | None = Query(default=None, ge=0, le=100),
    db: Session = Depends(get_db),
):
    confidence_rank = {"low": 1, "medium": 2, "high": 3}
    rows = db.query(Station).order_by(Station.id).all()
    from ..core.station_trust import station_trust
    ids = [row.id for row in rows]
    reports_by_station = defaultdict(list)
    verifications_by_station = defaultdict(list)
    if ids:
        for report in db.query(StationReport).filter(StationReport.station_id.in_(ids)).all(): reports_by_station[report.station_id].append(report)
        for verification in db.query(StationVerification).filter(StationVerification.station_id.in_(ids)).all(): verifications_by_station[verification.station_id].append(verification)
    cfg = load_config()
    trust_by_station = {row.id: station_trust(row, reports_by_station[row.id], verifications_by_station[row.id], cfg) for row in rows}
    vehicle = db.get(Vehicle, compatible_with_vehicle_id) if compatible_with_vehicle_id is not None else None
    vehicle_connector = vehicle.connector_type if vehicle else None
    filtered = []
    for row in rows:
        station = _station_out(row, db, trust_by_station[row.id])
        if type and station["type"] != type:
            continue
        if state and (station.get("state") or "").casefold() != state.casefold():
            continue
        if city and (station.get("city") or "").casefold() != city.casefold():
            continue
        if operator and operator.casefold() not in (station.get("operator") or "").casefold():
            continue
        kind = getattr(row, "charging_type", None) or ("swap" if station["type"] == "swap" else None)
        if charging_type and kind != charging_type:
            continue
        if min_power_kw is not None and (station["power_kw"] is None or station["power_kw"] < min_power_kw):
            continue
        if connectors_min is not None and len([c for c in station["connector_types"] if c not in ("unknown", "other")]) < connectors_min:
            continue
        if access and (getattr(row, "access", None) or "unknown") != access:
            continue
        if compatible_with_vehicle_id is not None:
            known_connectors = [c for c in station["connector_types"] if c not in ("unknown", "other")]
            station["connector_compatible"] = (vehicle_connector in known_connectors) if vehicle_connector and known_connectors else None
        if trust_status and station["verification_status"] != trust_status:
            continue
        if min_trust_score is not None and station["trust_score"] < min_trust_score:
            continue
        if connector and connector not in station["connector_types"]:
            continue
        if min_confidence:
            if min_confidence not in confidence_rank:
                raise ApiError(422, "VALIDATION_ERROR", "Check the highlighted fields.", {"min_confidence": "must be low, medium or high"})
            if confidence_rank.get(station["data_confidence"], 0) < confidence_rank[min_confidence]:
                continue
        distance = None
        if lat is not None and lon is not None:
            distance = haversine_km(lat, lon, station["latitude"], station["longitude"])
            if radius_km is not None and distance > radius_km:
                continue
        filtered.append((distance, station))
    if lat is not None and lon is not None:
        filtered.sort(key=lambda pair: pair[0])
    items = [station for _, station in filtered][:limit]
    def _utc(ts):
        return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
    timestamps = [
        _utc(ts) for station in items
        for ts in (station["availability_as_of"], station["last_verified_at"]) if ts is not None
    ]
    data_as_of = dt(max(timestamps)) if timestamps else None
    return {"items": items, "count": len(items), "data_as_of": data_as_of}


@router.get("/stations/nearby", response_model=StationListOut)
def nearby_stations(lat: float = Query(), lon: float = Query(), radius_km: float = Query(default=25, gt=0, le=300),
                    limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    return list_stations(lat=lat, lon=lon, radius_km=radius_km, limit=limit, db=db)


@router.get("/stations/reliable", response_model=StationListOut)
def reliable_stations(min_trust_score: float = Query(default=60, ge=0, le=100), limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    return list_stations(min_trust_score=min_trust_score, limit=limit, db=db)


@router.get("/stations/{station_id}", response_model=StationOut)
def get_station(station_id: str, db: Session = Depends(get_db)):
    station = db.get(Station, station_id)
    if station is None:
        raise ApiError(404, "NOT_FOUND", "Station not found.")
    return _station_out(station, db)


@router.get("/stations/{station_id}/trust-score")
def station_trust_score(station_id: str, db: Session = Depends(get_db)):
    station = db.get(Station, station_id)
    if station is None: raise ApiError(404, "NOT_FOUND", "Station not found.")
    return _trust(station, db)


@router.get("/stations/{station_id}/reports", response_model=list[StationReportOut])
def station_reports(station_id: str, db: Session = Depends(get_db)):
    if db.get(Station, station_id) is None: raise ApiError(404, "NOT_FOUND", "Station not found.")
    rows = db.query(StationReport).filter(StationReport.station_id == station_id).order_by(StationReport.created_at.desc()).limit(100).all()
    return [{"id": r.id, "station_id": r.station_id, "report_category": r.report_category,
             "reported_status": r.reported_status, "connector_types": r.connector_types or [],
             "description": r.description, "evidence_url": r.evidence_url,
             "review_status": r.review_status, "created_at": dt(r.created_at)} for r in rows]


@router.post("/stations/{station_id}/reports", response_model=StationReportOut, status_code=201)
def create_station_report(station_id: str, payload: StationReportCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if db.get(Station, station_id) is None: raise ApiError(404, "NOT_FOUND", "Station not found.")
    now = datetime.now(timezone.utc)
    recent = db.query(StationReport).filter(StationReport.reporter_id == user.id, StationReport.created_at >= now - timedelta(hours=1)).count()
    if recent >= 8: raise ApiError(429, "RATE_LIMITED", "Report limit reached; try again later.")
    duplicate = db.query(StationReport).filter(StationReport.station_id == station_id, StationReport.reporter_id == user.id,
        StationReport.report_category == payload.report_category, StationReport.created_at >= now - timedelta(hours=24)).first()
    if duplicate: raise ApiError(409, "CONFLICT", "You already submitted this report for this station recently.")
    if payload.evidence_url and not payload.evidence_url.startswith("https://"):
        raise ApiError(422, "VALIDATION_ERROR", "Evidence links must use HTTPS.", {"evidence_url": "must be an HTTPS URL"})
    row = StationReport(station_id=station_id, reporter_id=user.id, report_category=payload.report_category,
        reported_status=payload.reported_status, connector_types=payload.connector_types,
        description=payload.description, evidence_url=payload.evidence_url, review_status="pending", created_at=now)
    db.add(row); db.commit(); db.refresh(row)
    return {"id": row.id, "station_id": row.station_id, "report_category": row.report_category,
            "reported_status": row.reported_status, "connector_types": row.connector_types or [],
            "description": row.description, "evidence_url": row.evidence_url,
            "review_status": row.review_status, "created_at": dt(row.created_at)}


@router.post("/stations/{station_id}/verify")
def verify_station(station_id: str, payload: StationVerificationCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "admin" and not (settings.app_env != "production" and user.is_demo):
        raise ApiError(403, "FORBIDDEN", "Only an administrator can verify station operations.")
    station = db.get(Station, station_id)
    if station is None: raise ApiError(404, "NOT_FOUND", "Station not found.")
    now = datetime.now(timezone.utc)
    expires = payload.expiry_at
    if expires and (expires.tzinfo is None or expires <= now):
        raise ApiError(422, "VALIDATION_ERROR", "Verification expiry must be a future timestamp with a timezone.", {"expiry_at": "must be in the future"})
    record = StationVerification(station_id=station_id, verification_source=payload.verification_source,
        verification_result=payload.verification_result, confidence=payload.confidence, verified_at=now,
        expiry_at=expires, verifier_id=user.id)
    db.add(record)
    status_aliases = {"operational": "working", "out_of_service": "out_of_service", "non_existent": "non_existent",
                      "temporarily_closed": "temporarily_closed", "permanently_closed": "out_of_service"}
    for report in db.query(StationReport).filter(StationReport.station_id == station_id,
                                                  StationReport.review_status == "pending",
                                                  StationReport.reported_status == status_aliases[payload.verification_result]).all():
        report.review_status = "confirmed"
    station.last_verified_at = now
    station.verification_status = "verified" if payload.verification_result == "operational" else "unavailable"
    station.availability = "available" if payload.verification_result == "operational" else "unavailable"
    station.availability_as_of = now
    db.commit()
    return _trust(station, db)


@router.patch("/stations/{station_id}", response_model=StationOverrideOut)
def patch_station(
    station_id: str,
    payload: StationPatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    station = db.get(Station, station_id)
    if station is None:
        raise ApiError(404, "NOT_FOUND", "Station not found.")
    station.availability = payload.availability
    station.availability_as_of = datetime.now(timezone.utc)
    station.overridden = True
    db.commit()
    db.refresh(station)
    return {**to_station(station), "overridden": True}


@router.get("/geocode", response_model=GeocodeResponse)
def geocode(q: str = Query(min_length=1, max_length=300), db: Session = Depends(get_db)):
    return {"items": geocode_search(db, q)}
