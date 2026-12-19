from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.calc import haversine_km
from ..db import get_db
from ..models import EvDealer, EvGovernmentSource, EvManufacturer, Station, VehicleCatalog
from ..schemas import (CoverageCity, CoverageState, DealerListOut,
                       DealerOut, GovernmentSourceOut, ManufacturerOut, RegionalCoverageOut)
from ..serializers import dt

router = APIRouter()
REGIONAL_STATES = ("Madhya Pradesh", "Maharashtra")


@router.get("/manufacturers", response_model=list[ManufacturerOut])
def manufacturers(state: str | None = None, db: Session = Depends(get_db)):
    rows = db.query(EvManufacturer).order_by(EvManufacturer.name).all()
    return [{"id": r.id, "name": r.name, "segments": r.segments or [], "website": r.website,
             "source_url": r.source_url, "state_presence": r.state_presence or [], "source_name": r.source_name,
             "verification_status": r.verification_status, "last_updated": dt(r.last_updated), "retrieved_at": dt(r.retrieved_at)}
            for r in rows if not state or state in (r.state_presence or [])]


@router.get("/dealers", response_model=DealerListOut)
def dealers(state: str | None = None, city: str | None = None, manufacturer: str | None = None,
            category: str | None = Query(default=None, pattern="^(sales|service|both)$"),
            q: str | None = None, lat: float | None = None, lon: float | None = None,
            radius_km: float | None = Query(default=None, gt=0), page: int = Query(default=1, ge=1),
            page_size: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(EvDealer).order_by(EvDealer.name).all()
    matching = []
    for r in rows:
        if state and r.state.casefold() != state.casefold(): continue
        if city and r.city.casefold() != city.casefold(): continue
        if manufacturer and (r.manufacturer or "").casefold() != manufacturer.casefold(): continue
        if category and r.category != category: continue
        if q and q.casefold() not in f"{r.name} {r.manufacturer or ''} {r.address or ''} {r.city}".casefold(): continue
        if radius_km is not None:
            if lat is None or lon is None or r.latitude is None or r.longitude is None: continue
            if haversine_km(lat, lon, r.latitude, r.longitude) > radius_km: continue
        matching.append(r)
    start = (page - 1) * page_size
    items = matching[start:start + page_size]
    as_of = max((r.last_updated for r in items), default=None)
    return {"items": [_dealer_out(r) for r in items], "count": len(matching), "page": page, "page_size": page_size, "data_as_of": dt(as_of)}


@router.get("/dealers/{dealer_id}", response_model=DealerOut)
def dealer(dealer_id: str, db: Session = Depends(get_db)):
    row = db.get(EvDealer, dealer_id)
    if row is None:
        from ..security import ApiError
        raise ApiError(404, "NOT_FOUND", "Dealer not found.")
    return _dealer_out(row)


def _dealer_out(r):
    return {"id": r.id, "name": r.name, "manufacturer": r.manufacturer, "address": r.address,
            "city": r.city, "state": r.state, "pin_code": r.pin_code, "latitude": r.latitude,
            "longitude": r.longitude, "phone": r.phone, "website_url": r.website_url,
            "category": r.category, "verification_status": r.verification_status,
            "source_url": r.source_url, "source_name": r.source_name, "last_updated": dt(r.last_updated),
            "retrieved_at": dt(r.retrieved_at), "licence": r.licence, "attribution": r.attribution}


@router.get("/gov-sources", response_model=list[GovernmentSourceOut])
def government_sources(state: str | None = None, topic: str | None = None,
                       db: Session = Depends(get_db)):
    rows = db.query(EvGovernmentSource).order_by(EvGovernmentSource.state, EvGovernmentSource.topic, EvGovernmentSource.title).all()
    return [{"id": r.id, "state": r.state, "topic": r.topic, "title": r.title, "publisher": r.publisher,
             "url": r.url, "published_on": r.published_on, "policy_status": r.policy_status,
             "summary_note": r.summary_note, "retrieved_at": dt(r.retrieved_at), "source_name": r.source_name,
             "verification_status": r.verification_status, "last_updated": dt(r.last_updated),
             "licence": r.licence, "attribution": r.attribution}
            for r in rows if (not state or r.state.casefold() == state.casefold()) and (not topic or r.topic == topic)]


def _coverage(rows, verified):
    return {"total": len(rows), "verified": sum(1 for row in rows if verified(row)),
            "unverified": sum(1 for row in rows if not verified(row))}


@router.get("/regional/coverage", response_model=RegionalCoverageOut)
def regional_coverage(db: Session = Depends(get_db)):
    stations = db.query(Station).filter(Station.state.in_(REGIONAL_STATES)).all()
    dealers = db.query(EvDealer).filter(EvDealer.state.in_(REGIONAL_STATES)).all()
    models = db.query(VehicleCatalog).all()
    states = []
    for state in REGIONAL_STATES:
        ss = [r for r in stations if r.state == state]
        ds = [r for r in dealers if r.state == state]
        ms = [r for r in models if state in (getattr(r, "state_available", None) or [])]
        city_names = sorted({r.city for r in ss + ds if r.city} | {city for r in ms for city in (getattr(r, "city_available", None) or [])})
        city_rows = []
        for city in city_names:
            css = [r for r in ss if (r.city or "Unknown") == city]
            cds = [r for r in ds if r.city == city]
            cms = [r for r in ms if city in (getattr(r, "city_available", None) or [])]
            city_rows.append(CoverageCity(city=city,
                stations=_coverage(css, lambda x: getattr(x, "verification_status", "unverified") == "verified"),
                dealers=_coverage(cds, lambda x: x.verification_status == "verified"),
                models=_coverage(cms, lambda x: bool(x.verified))))
        states.append(CoverageState(state=state,
            stations=_coverage(ss, lambda x: getattr(x, "verification_status", "unverified") == "verified"),
            dealers=_coverage(ds, lambda x: x.verification_status == "verified"),
            models=_coverage(ms, lambda x: bool(x.verified)), cities=city_rows))
    timestamps = [r.last_updated for r in dealers] + [r.last_verified_at for r in stations if r.last_verified_at]
    timestamps += [r.retrieved_at for r in models if r.retrieved_at]
    return {"states": states, "data_as_of": dt(max(timestamps, default=None))}
