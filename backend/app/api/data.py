from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.calc import haversine_km
from ..db import get_db
from ..models import Station, User, Vehicle, VehicleCatalog
from ..schemas import (
    CatalogListOut, GeocodeResponse, StationListOut, StationOut, StationOverrideOut,
    StationPatch,
)
from ..security import ApiError, current_user
from ..serializers import dt, to_catalog, to_station
from ..services import geocode_search

router = APIRouter()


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
    db: Session = Depends(get_db),
):
    confidence_rank = {"low": 1, "medium": 2, "high": 3}
    rows = db.query(Station).order_by(Station.id).all()
    vehicle = db.get(Vehicle, compatible_with_vehicle_id) if compatible_with_vehicle_id is not None else None
    vehicle_connector = vehicle.connector_type if vehicle else None
    filtered = []
    for row in rows:
        station = to_station(row)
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
    timestamps = [
        ts for station in items
        for ts in (station["availability_as_of"], station["last_verified_at"]) if ts is not None
    ]
    data_as_of = dt(max(timestamps)) if timestamps else None
    return {"items": items, "count": len(items), "data_as_of": data_as_of}


@router.get("/stations/{station_id}", response_model=StationOut)
def get_station(station_id: str, db: Session = Depends(get_db)):
    station = db.get(Station, station_id)
    if station is None:
        raise ApiError(404, "NOT_FOUND", "Station not found.")
    return to_station(station)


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
