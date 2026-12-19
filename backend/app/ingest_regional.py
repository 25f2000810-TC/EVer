"""Validate and import regional datasets, conservatively and idempotently."""
import argparse
import csv
import json
import logging
from datetime import date, datetime
from pathlib import Path

from . import config as _config  # loads backend/root .env before database URL selection
from .db import SessionLocal
from .models import EvDealer, EvGovernmentSource, EvManufacturer, Station, VehicleCatalog
from .regional import REGIONAL_DIR, dedupe_stations, in_city_scope, load_bounds, normalise_connector, normalise_power, validate_record

log = logging.getLogger("regional_import")
FILES = {"ev_manufacturers": "ev_manufacturers.json", "ev_specs": "ev_specs.json",
         "ev_dealers": "ev_dealers.json", "charging_stations": "charging_stations.json",
         "ev_government_sources": "ev_government_sources.json"}

def parse_dt(value):
    if not value: return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))

def parse_date(value):
    if not value: return None
    return date.fromisoformat(str(value)[:10])

def _read(dataset, path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            return [r for r in csv.DictReader(line for line in f if not line.lstrip().startswith("#"))]
    return json.loads(path.read_text(encoding="utf-8"))

def _csv_normalise(dataset, row):
    row = dict(row)
    row["source_name"] = row.get("source_name") or "manual"
    row["retrieved_at"] = row.pop("retrieved_on", None)
    row["last_updated"] = row.get("verified_on") or row.get("retrieved_at")
    verified = bool(row.get("verified_by") and row.get("verified_on"))
    row["verification_status"] = "verified" if verified else "estimated"
    row["verified"] = verified
    for key in ("latitude", "longitude", "battery_capacity_kwh", "certified_range_km", "consumption_kwh_per_km", "charging_power_kw", "payload_capacity_kg"):
        if row.get(key) in (None, ""): row[key] = None
        elif row[key] is not None: row[key] = float(row[key])
    for key in ("segments", "state_presence", "state_available", "city_available"):
        if isinstance(row.get(key), str): row[key] = [v.strip() for v in row[key].split("|") if v.strip()]
    if dataset == "ev_specs": row["state_available"] = row.get("state_available") or ([row["state"]] if row.get("state") else [])
    if dataset == "ev_manufacturers" and not row.get("state"):
        row["state"] = (row.get("state_presence") or [None])[0]
    return row

def import_records(db, records_by_dataset, *, dry_run=False, bounds=None):
    bounds = bounds or load_bounds()
    report = {"imported": {}, "rejected": [], "duplicates": 0}
    candidates = {name: [] for name in FILES}
    for dataset, records in records_by_dataset.items():
        for raw in records:
            row = _csv_normalise(dataset, raw) if "retrieved_on" in raw else dict(raw)
            valid, reason = validate_record(dataset, row)
            if not valid:
                report["rejected"].append({"dataset": dataset, "id": row.get("id"), "reason": reason}); continue
            scoped, reason = in_city_scope(row, bounds, require_coordinates=dataset in ("ev_dealers", "charging_stations"))
            if not scoped:
                report["rejected"].append({"dataset": dataset, "id": row.get("id"), "reason": reason}); continue
            if dataset == "charging_stations":
                row["availability"] = row.get("availability") if row.get("availability_as_of") else "unknown"
                row["connector_types"] = list(dict.fromkeys(v for value in row.get("connector_types", []) if (v := normalise_connector(value))))
                row["power_kw"] = normalise_power(row.get("power_kw"))
            candidates[dataset].append(row)
    station_count = len(candidates["charging_stations"])
    candidates["charging_stations"] = dedupe_stations(candidates["charging_stations"])
    report["duplicates"] = station_count - len(candidates["charging_stations"])

    def upsert(model, ident, values, verified=False):
        current = db.get(model, ident)
        old_verified = (bool(getattr(current, "verified", False)) or getattr(current, "verification_status", None) == "verified") if current is not None else False
        if current is not None and old_verified and not verified: return False
        if current is None: current = model(id=ident); db.add(current)
        for key, value in values.items():
            if hasattr(current, key): setattr(current, key, value)
        return True

    imported = {key: 0 for key in candidates}
    for row in candidates["ev_manufacturers"]:
        values = {"name": row.get("name"), "segments": row.get("segments", []), "website": row.get("website"), "source_url": row["source_url"], "state_presence": row.get("state_presence", []), "source_name": row["source_name"], "verification_status": row["verification_status"], "last_updated": parse_dt(row["last_updated"]), "retrieved_at": parse_dt(row["retrieved_at"])}
        imported["ev_manufacturers"] += upsert(EvManufacturer, row["id"], values)
    for row in candidates["ev_specs"]:
        verified = bool(row.get("verified_by") and row.get("verified_on"))
        values = {"manufacturer": row["manufacturer"], "model": row["model"], "variant": row.get("variant"), "category": row["category"], "subtype": row.get("subtype"), "battery_capacity_kwh": row["battery_capacity_kwh"], "certified_range_km": row.get("certified_range_km"), "consumption_kwh_per_km": row.get("consumption_kwh_per_km"), "consumption_basis": row.get("consumption_basis"), "charging_method": row.get("charging_method"), "connector_type": row.get("connector_type"), "charging_power_kw": row.get("charging_power_kw"), "payload_capacity_kg": row.get("payload_capacity_kg"), "verified": verified, "source_url": row["source_url"], "retrieved_at": parse_dt(row["retrieved_at"]), "conflicts": row.get("conflicts", []), "segment": row.get("segment") or row["category"], "state_available": row.get("state_available", []), "city_available": row.get("city_available", []), "source_name": row["source_name"], "verification_status": row["verification_status"], "attribution": row.get("attribution")}
        imported["ev_specs"] += upsert(VehicleCatalog, row["id"], values, verified)
    for row in candidates["ev_dealers"]:
        values = {k: row.get(k) for k in ("name", "manufacturer", "address", "city", "state", "pin_code", "latitude", "longitude", "phone", "website_url", "category", "verification_status", "source_url", "source_name", "licence", "attribution")}
        values.update(last_updated=parse_dt(row["last_updated"]), retrieved_at=parse_dt(row["retrieved_at"]))
        imported["ev_dealers"] += upsert(EvDealer, row["id"], values, row.get("verification_status") == "verified")
    for row in candidates["ev_government_sources"]:
        values = {k: row.get(k) for k in ("state", "topic", "title", "publisher", "url", "policy_status", "summary_note", "source_name", "verification_status", "licence", "attribution")}
        values.update(published_on=parse_date(row.get("published_on")), retrieved_at=parse_dt(row["retrieved_at"]), last_updated=parse_dt(row["last_updated"]))
        imported["ev_government_sources"] += upsert(EvGovernmentSource, row["id"], values)
    for row in candidates["charging_stations"]:
        verified = row.get("verification_status") == "verified"
        values = {"name": row.get("name") or "Unknown", "latitude": row["latitude"], "longitude": row["longitude"], "type": "swap" if row.get("charging_type") == "swap" else "charger", "operator": row.get("operator"), "connector_types": row.get("connector_types", []), "power_kw": row.get("power_kw"), "availability": row.get("availability", "unknown"), "source": row.get("source", "manual"), "sources": row.get("sources", [row["source_name"]]), "data_confidence": row.get("data_confidence", "low"), "last_verified_at": parse_dt(row.get("last_verified_at")), "attribution": row.get("attribution"), "city": row.get("city"), "state": row.get("state"), "address": row.get("address"), "charging_type": row.get("charging_type"), "connector_count": row.get("connector_count"), "operating_hours": row.get("operating_hours"), "access": row.get("access", "unknown"), "source_url": row["source_url"], "source_name": row["source_name"], "retrieved_at": parse_dt(row["retrieved_at"])}
        imported["charging_stations"] += upsert(Station, row["id"], {**values, "verification_status": row.get("verification_status", "unverified")}, verified)
    report["imported"] = imported
    if not dry_run: db.commit()
    else: db.rollback()
    return report

def load_files():
    datasets = {key: _read(key, REGIONAL_DIR / filename) for key, filename in FILES.items()}
    inbox = REGIONAL_DIR / "inbox"
    for dataset, path in (("ev_specs", "specs.csv"), ("ev_dealers", "dealers.csv"), ("ev_government_sources", "government_sources.csv"), ("ev_manufacturers", "manufacturers.csv")):
        csv_path = inbox / path
        if csv_path.exists(): datasets[dataset].extend(_csv_normalise(dataset, r) for r in _read(dataset, csv_path))
    return datasets

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--from-files", action="store_true", help="read canonical JSON and CSV inbox files")
    group.add_argument("--dry-run", action="store_true", help="validate and report without committing")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from .db import Base, engine
    Base.metadata.create_all(bind=engine)
    from .main import _ensure_additive_columns
    _ensure_additive_columns()
    with SessionLocal() as db:
        report = import_records(db, load_files(), dry_run=args.dry_run)
    (REGIONAL_DIR / "regional_import_report.json").write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))

if __name__ == "__main__": main()
