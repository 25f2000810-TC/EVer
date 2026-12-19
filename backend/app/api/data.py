from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.calc import haversine_km
from ..db import get_db
from ..models import Station, User, VehicleCatalog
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
        if q:
            needle = q.lower()
            haystack = f"{item['manufacturer']} {item['model']} {item['variant'] or ''}".lower()
            if needle not in haystack:
                continue
        items.append(item)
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
    db: Session = Depends(get_db),
):
    confidence_rank = {"low": 1, "medium": 2, "high": 3}
    rows = db.query(Station).order_by(Station.id).all()
    filtered = []
    for row in rows:
        station = to_station(row)
        if type and station["type"] != type:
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
