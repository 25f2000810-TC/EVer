import json
import time
from threading import Lock
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from .models import Delivery, GeocodeCache, Profile, Station, User, Vehicle, VehicleCatalog
from .config import settings
from .security import hash_password

DATA_DIR = Path(__file__).resolve().parent / "data"

DEMO_EMAIL = "demo@ever.app"
DEMO_PASSWORD = "demo1234"
DEMO_NAME = "Demo Fleet Manager"

DEFAULT_DEPOT = {"latitude": 23.1815, "longitude": 79.9864, "label": "Demo Depot, Jabalpur"}

GEOCODE_SEED = [
    {"label": "Jabalpur Railway Station", "latitude": 23.1686, "longitude": 79.9518},
    {"label": "Jabalpur City Center", "latitude": 23.1815, "longitude": 79.9864},
    {"label": "Demo Depot, Jabalpur", "latitude": 23.1815, "longitude": 79.9864},
    {"label": "Rani Durgavati Museum", "latitude": 23.1702, "longitude": 79.9320},
    {"label": "Madan Mahal Fort", "latitude": 23.1489, "longitude": 79.9147},
    {"label": "Jabalpur Airport", "latitude": 23.1778, "longitude": 80.0520},
    {"label": "Wright Town", "latitude": 23.1604, "longitude": 79.9220},
    {"label": "Napier Town", "latitude": 23.1667, "longitude": 79.9333},
    {"label": "Vijay Nagar", "latitude": 23.2048, "longitude": 79.9700},
    {"label": "Karmeta", "latitude": 23.1993, "longitude": 79.9436},
    {"label": "Bahoriband, Madhya Pradesh", "latitude": 23.66, "longitude": 80.06462},
    {"label": "Bahoriband", "latitude": 23.66, "longitude": 80.06462},
]


def parse_iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def seed_catalog(db: Session, reset: bool = False) -> int:
    rows = json.loads((DATA_DIR / "ev_catalog.json").read_text(encoding="utf-8"))
    seed_ids = [row["id"] for row in rows]
    # Remove retired fictional demo catalog rows if an older database still has them.
    db.query(VehicleCatalog).filter(VehicleCatalog.id.like("seed-cat-%")).delete(synchronize_session=False)
    if reset:
        db.query(VehicleCatalog).filter(VehicleCatalog.id.in_(seed_ids)).delete(synchronize_session=False)
    for row in rows:
        item = VehicleCatalog(
            id=row["id"],
            manufacturer=row["manufacturer"],
            model=row["model"],
            variant=row.get("variant"),
            category=row["category"],
            subtype=row.get("subtype"),
            battery_capacity_kwh=row["battery_capacity_kwh"],
            certified_range_km=row.get("certified_range_km"),
            consumption_kwh_per_km=row.get("consumption_kwh_per_km"),
            consumption_basis=row.get("consumption_basis"),
            charging_method=row.get("charging_method"),
            connector_type=row.get("connector_type"),
            charging_power_kw=row.get("charging_power_kw"),
            payload_capacity_kg=row.get("payload_capacity_kg"),
            verified=bool(row.get("verified", False)),
            source_url=row["source_url"],
            retrieved_at=parse_iso(row["retrieved_at"]),
            conflicts=row.get("conflicts", []),
            segment=row.get("segment") or row.get("category"),
            state_available=row.get("state_available", []),
            city_available=row.get("city_available", []),
            source_name=row.get("source_name"),
            verification_status=row.get("verification_status"),
            attribution=row.get("attribution"),
        )
        db.merge(item)
    db.commit()
    return db.query(VehicleCatalog).count()


def seed_stations(db: Session, reset: bool = False) -> int:
    rows = json.loads((DATA_DIR / "stations_seed.json").read_text(encoding="utf-8"))
    # HPCL's official directory is a station listing, not live availability data.
    # Keep all such points explicitly unverified and availability unknown.
    official_path = DATA_DIR / "stations_official.json"
    if official_path.exists():
        rows += json.loads(official_path.read_text(encoding="utf-8"))
    if reset:
        db.query(Station).filter(Station.source == "seed").delete(synchronize_session=False)
    for row in rows:
        item = Station(
            id=row["id"],
            name=row["name"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            type=row["type"],
            operator=row.get("operator"),
            connector_types=row.get("connector_types", []),
            power_kw=row.get("power_kw"),
            tariff_inr_per_kwh=row.get("tariff_inr_per_kwh"),
            swap_price_inr_per_kwh=row.get("swap_price_inr_per_kwh"),
            swap_networks=row.get("swap_networks", []),
            availability=row.get("availability", "unknown"),
            availability_as_of=parse_iso(row.get("availability_as_of")),
            overridden=False,
            source=row.get("source", "seed"),
            sources=row.get("sources", ["seed"]),
            data_confidence=row.get("data_confidence", "low"),
            last_verified_at=parse_iso(row.get("last_verified_at")),
            attribution=row.get("attribution"),
            city=row.get("city"),
            state=row.get("state"),
            address=row.get("address"),
            charging_type=row.get("charging_type"),
            access=row.get("access", "unknown"),
            source_url=row.get("source_url"),
            source_name=row.get("source_name"),
            verification_status=row.get("verification_status", "unverified"),
            licence=row.get("licence"),
            retrieved_at=parse_iso(row.get("retrieved_at")),
        )
        db.merge(item)
    db.commit()
    return db.query(Station).count()


def seed_demo_vehicles_and_deliveries(db: Session, user: User, reset: bool = False) -> tuple[int, int]:
    if reset:
        db.query(Delivery).filter(Delivery.user_id == user.id).delete()
        db.query(Vehicle).filter(Vehicle.user_id == user.id).delete()
    else:
        if db.query(Vehicle).filter(Vehicle.user_id == user.id).count() > 0:
            return (
                db.query(Vehicle).filter(Vehicle.user_id == user.id).count(),
                db.query(Delivery).filter(Delivery.user_id == user.id).count(),
            )
    vehicle_rows = json.loads((DATA_DIR / "vehicles_seed.json").read_text(encoding="utf-8"))
    for row in vehicle_rows:
        data = dict(row)
        soc_pct = data.pop("current_soc_percent", data.pop("soc", 0))
        data["soc"] = float(soc_pct) / 100.0
        soh_pct = data.pop("soh_percent", None)
        data["soh"] = None if soh_pct is None else float(soh_pct) / 100.0
        data.pop("soh_decimal", None)
        db.add(Vehicle(user_id=user.id, **data))
    delivery_rows = json.loads((DATA_DIR / "deliveries_seed.json").read_text(encoding="utf-8"))
    seed_deadlines = [parse_iso(row["deadline_at"]) for row in delivery_rows if row.get("deadline_at")]
    deadline_anchor = min(seed_deadlines) if seed_deadlines else None
    reset_at = datetime.now(timezone.utc)
    for row in delivery_rows:
        data = dict(row)
        if isinstance(data.get("deadline_at"), str):
            seeded_deadline = parse_iso(data["deadline_at"])
            # Keep the seed's deadline spacing, but rebase it on each demo reset
            # so demo jobs never become permanently overdue as the calendar moves.
            data["deadline_at"] = reset_at + timedelta(hours=12) + (seeded_deadline - deadline_anchor)
        data.setdefault("status", "pending")
        db.add(Delivery(user_id=user.id, **data))
    db.commit()
    return (
        db.query(Vehicle).filter(Vehicle.user_id == user.id).count(),
        db.query(Delivery).filter(Delivery.user_id == user.id).count(),
    )


def ensure_demo_user(db: Session, reset: bool = False) -> User:
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if user is None:
        user = User(
            full_name=DEMO_NAME,
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            is_demo=True,
            role="user",
            onboarding_completed=True,
        )
        db.add(user)
        db.flush()
    if reset:
        user.full_name = DEMO_NAME
        user.onboarding_completed = True
        user.is_demo = True
    user.role = "admin" if settings.app_env != "production" else "user"
    profile = db.get(Profile, user.id)
    if profile is None:
        profile = Profile(
            user_id=user.id,
            organization_name="Demo Fleet Co.",
            phone=None,
            city="Jabalpur",
            fleet_role="fleet_manager",
            depot_lat=DEFAULT_DEPOT["latitude"],
            depot_lon=DEFAULT_DEPOT["longitude"],
            depot_label=DEFAULT_DEPOT["label"],
        )
        db.add(profile)
    elif reset:
        profile.organization_name = "Demo Fleet Co."
        profile.city = "Jabalpur"
        profile.fleet_role = "fleet_manager"
        profile.depot_lat = DEFAULT_DEPOT["latitude"]
        profile.depot_lon = DEFAULT_DEPOT["longitude"]
        profile.depot_label = DEFAULT_DEPOT["label"]
    db.commit()
    db.refresh(user)
    return user


def seed_all(db: Session, reset: bool = False) -> dict:
    if reset:
        from .models import OptimizationRun
        user = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if user is not None:
            db.query(OptimizationRun).filter(OptimizationRun.user_id == user.id).delete()
            db.commit()
    catalog_count = seed_catalog(db, reset=reset)
    stations_count = seed_stations(db, reset=reset)
    user = ensure_demo_user(db, reset=reset)
    vehicles_count, deliveries_count = seed_demo_vehicles_and_deliveries(db, user, reset=reset)
    return {
        "status": "ok",
        "vehicles_count": vehicles_count,
        "deliveries_count": deliveries_count,
        "stations_count": stations_count,
        "catalog_count": catalog_count,
        "seeded_at": datetime.now(timezone.utc),
    }


_GEOCODE_LOCK = Lock()
_LAST_NOMINATIM_CALL = 0.0

def geocode_search(db: Session, query: str) -> list[dict]:
    key = query.strip().lower()
    cached = db.get(GeocodeCache, key)
    if cached is not None:
        return [{**item, "source": "cache"} for item in cached.results]
    words = [word for word in key.replace(",", " ").split() if word]
    matches = []
    for place in GEOCODE_SEED:
        label_lower = place["label"].lower()
        if key in label_lower or (words and all(word in label_lower for word in words)):
            matches.append(place)
    matches = matches[:5]
    if matches:
        stored = [{"label": item["label"], "latitude": item["latitude"], "longitude": item["longitude"]} for item in matches]
        db.merge(GeocodeCache(query=key, results=stored, source="seed", updated_at=datetime.now(timezone.utc)))
        db.commit()
        return [{**item, "source": "seed"} for item in stored]

    global _LAST_NOMINATIM_CALL
    with _GEOCODE_LOCK:
        delay = 1.0 - (time.monotonic() - _LAST_NOMINATIM_CALL)
        if delay > 0:
            time.sleep(delay)
        _LAST_NOMINATIM_CALL = time.monotonic()
    url = settings.nominatim_url
    user_agent = settings.ingest_user_agent
    try:
        response = httpx.get(
            url,
            params={"q": query, "format": "jsonv2", "limit": 5},
            headers={"User-Agent": user_agent},
            timeout=3.0,
        )
        response.raise_for_status()
        matches = [
            {"label": item["display_name"], "latitude": float(item["lat"]), "longitude": float(item["lon"])}
            for item in response.json()
        ]
        source = "nominatim"
    except Exception:
        matches = []
        source = "cache"
    stored = [{"label": item["label"], "latitude": item["latitude"], "longitude": item["longitude"]} for item in matches]
    db.merge(GeocodeCache(query=key, results=stored, source=source, updated_at=datetime.now(timezone.utc)))
    db.commit()
    return [{**item, "source": source} for item in stored]

