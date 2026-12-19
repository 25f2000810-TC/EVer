"""Conservative validation and normalisation helpers for regional source data."""
import json
import math
import re
from difflib import SequenceMatcher
from pathlib import Path

REGIONAL_DIR = Path(__file__).resolve().parent / "data" / "regional"
ALLOWED_STATES = {"Madhya Pradesh", "Maharashtra"}
CONNECTORS = {"type2", "ccs2", "chademo", "gbt", "bharat_ac001", "bharat_dc001", "leccs", "ac_15a_socket", "proprietary", "other", "unknown"}
CONNECTOR_ALIASES = {
    "type 2": "type2", "type2": "type2", "mennekes": "type2",
    "ccs2": "ccs2", "ccs type 2": "ccs2", "ccs": "ccs2", "chademo": "chademo",
    "type2 combo": "ccs2", "type 2 combo": "ccs2",
    "gb/t": "gbt", "gbt": "gbt", "bharat ac001": "bharat_ac001",
    "bharat dc001": "bharat_dc001", "leccs": "leccs", "15a": "ac_15a_socket",
    "ac 15a socket": "ac_15a_socket", "unknown": "unknown", "other": "other",
}
OPERATOR_ALIASES = {
    "tata power ez charge": ("tata power ez charge", "tatapower ez charge", "ez charge"),
    "statiq": ("statiq",), "chargezone": ("chargezone", "charge zone"),
    "jio-bp pulse": ("jio-bp pulse", "jio bp pulse"), "zeon": ("zeon",),
    "ather grid": ("ather grid",), "kazam": ("kazam",), "glida": ("glida",),
    "msedcl powerupev": ("msedcl powerupev", "powerupev"),
}

def normalise_connector(value):
    if value is None or str(value).strip() == "": return None
    key = re.sub(r"\s+", " ", str(value).strip().lower().replace("_", " "))
    return CONNECTOR_ALIASES.get(key, "other")

def normalise_power(value):
    if value is None: return None
    numbers = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:kw|kilowatt)?", str(value), flags=re.I)
    valid = [float(n) for n in numbers if 0.1 <= float(n) <= 600]
    return max(valid) if valid else None

def normalise_operator(value):
    if value is None or not str(value).strip(): return None
    source = str(value).strip()
    key = re.sub(r"[^a-z0-9]+", " ", source.lower()).strip()
    for canonical, aliases in OPERATOR_ALIASES.items():
        if any(re.sub(r"[^a-z0-9]+", " ", alias.lower()).strip() in key for alias in aliases):
            return canonical
    return source

def haversine_km(a_lat, a_lon, b_lat, b_lon):
    from math import asin, cos, radians, sin, sqrt
    dlat, dlon = radians(b_lat-a_lat), radians(b_lon-a_lon)
    value = sin(dlat/2)**2 + cos(radians(a_lat))*cos(radians(b_lat))*sin(dlon/2)**2
    return 6371 * 2 * asin(sqrt(min(1, value)))

def in_city_scope(record, bounds, *, require_coordinates=False):
    if record.get("state") not in ALLOWED_STATES:
        return False, "state outside Madhya Pradesh/Maharashtra scope"
    city_bounds = bounds.get("cities", {}).get(record["state"], {}).get(record.get("city"))
    lat, lon = record.get("latitude"), record.get("longitude")
    if lat is None or lon is None:
        if require_coordinates: return False, "coordinates missing; cannot verify regional scope"
        return True, ""
    if not city_bounds or len(city_bounds) != 4:
        return False, "city bounding box not configured"
    south, west, north, east = city_bounds
    if not (south <= lat <= north and west <= lon <= east):
        return False, "coordinates outside configured city bounding box"
    return True, ""

def validate_record(dataset, row):
    required = {"id", "source_url", "source_name", "state", "verification_status", "last_updated", "retrieved_at"}
    missing = sorted(k for k in required if row.get(k) in (None, ""))
    if missing: return False, f"missing required fields: {', '.join(missing)}"
    if row["verification_status"] not in {"verified", "estimated", "community_reported", "unverified", "unavailable"}:
        return False, "invalid verification_status"
    for key in ("last_updated", "retrieved_at"):
        try:
            timestamp = str(row[key]).replace("Z", "+00:00")
            if __import__("datetime").datetime.fromisoformat(timestamp).tzinfo is None: return False, f"{key} must include a UTC offset"
        except ValueError:
            return False, f"{key} must be ISO 8601"
    if not str(row["source_url"]).startswith(("https://", "http://")):
        return False, "source_url must be an http(s) URL"
    for key in ("latitude", "longitude"):
        value = row.get(key)
        limit = 90 if key == "latitude" else 180
        if value is not None and (not isinstance(value, (int, float)) or not math.isfinite(value) or not -limit <= value <= limit):
            return False, f"{key} must be numeric and in range"
    if (row.get("latitude") is None) != (row.get("longitude") is None):
        return False, "latitude and longitude must be supplied together"
    if row.get("source_name") == "test_fixture": return False, "test_fixture excluded from imports"
    if dataset == "ev_specs":
        if not row.get("manufacturer") or not row.get("model") or row.get("battery_capacity_kwh") is None:
            return False, "spec requires manufacturer, model and battery_capacity_kwh"
        if row.get("category") not in {"two_wheeler", "three_wheeler", "four_wheeler"}:
            return False, "invalid vehicle category"
        battery = row["battery_capacity_kwh"]
        if not isinstance(battery, (int, float)) or not math.isfinite(battery) or battery <= 0:
            return False, "battery_capacity_kwh must be positive"
    if dataset == "ev_manufacturers" and not row.get("name"):
        return False, "manufacturer requires name"
    if dataset == "ev_manufacturers" and any(value not in {"two_wheeler", "three_wheeler", "four_wheeler", "commercial"} for value in (row.get("segments") or [])):
        return False, "manufacturer contains an invalid segment"
    if dataset == "ev_dealers" and not all(row.get(k) for k in ("name", "city", "state")):
        return False, "dealer requires name, city and state"
    if dataset == "ev_dealers" and row.get("category") not in {"sales", "service", "both"}:
        return False, "dealer category must be sales, service or both"
    if dataset == "ev_government_sources":
        if not all(row.get(k) for k in ("title", "publisher", "url", "topic", "policy_status")):
            return False, "government source requires title, publisher, URL, topic and policy_status"
        if row.get("topic") not in {"policy", "registration_stats", "incentive", "charging_programme", "other"}:
            return False, "invalid government-source topic"
        if len(row.get("summary_note") or "") > 300: return False, "summary_note exceeds 300 characters"
        if not row.get("published_on"): return False, "published_on is required"
    if dataset == "charging_stations":
        if row.get("source") not in (None, "ocm", "osm", "govt_dataset", "manual", "seed"):
            return False, "invalid station source"
        if row.get("charging_type") not in (None, "ac", "dc", "swap"):
            return False, "invalid charging_type"
        if row.get("access") not in (None, "public", "restricted", "unknown"):
            return False, "invalid station access"
        if row.get("availability", "unknown") not in ("unknown", "available", "unavailable"):
            return False, "invalid station availability"
    if row["verification_status"] == "verified" and not (row.get("verified_by") and row.get("verified_on")):
        return False, "verified records require verified_by and verified_on"
    for key in ("state_presence", "state_available"):
        if any(value not in ALLOWED_STATES for value in (row.get(key) or [])):
            return False, f"{key} contains an out-of-scope state"
    return True, ""

def station_duplicate(a, b):
    if haversine_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"]) > .075: return False
    a_operator, b_operator = (a.get("operator") or "").strip().casefold(), (b.get("operator") or "").strip().casefold()
    same_operator = bool(a_operator and b_operator and a_operator == b_operator)
    a_name, b_name = (a.get("name") or "").strip().casefold(), (b.get("name") or "").strip().casefold()
    name_score = SequenceMatcher(None, a_name, b_name).ratio() if a_name and b_name else 0
    return same_operator or name_score >= .8

def dedupe_stations(records):
    merged = []
    for row in records:
        existing = next((m for m in merged if station_duplicate(m, row)), None)
        if existing is None:
            merged.append(dict(row)); continue
        old_sources = existing.get("sources") or [existing.get("source_name")]
        new_sources = row.get("sources") or [row.get("source_name")]
        sources = list(dict.fromkeys(old_sources + new_sources))
        old_connectors, new_connectors = set(existing.get("connector_types") or []), set(row.get("connector_types") or [])
        old_power, new_power = existing.get("power_kw"), row.get("power_kw")
        connector_agrees = not old_connectors or not new_connectors or bool(old_connectors & new_connectors)
        power_agrees = old_power is None or new_power is None or abs(old_power - new_power) <= max(.2, .1 * max(old_power, new_power))
        attribution = list(dict.fromkeys(filter(None, (existing.get("attribution"), row.get("attribution")))))
        licences = list(dict.fromkeys(filter(None, (existing.get("licence"), row.get("licence")))))
        for key, value in row.items():
            if existing.get(key) in (None, "", []) and value not in (None, "", []): existing[key] = value
        existing["connector_types"] = sorted(old_connectors | new_connectors)
        if old_power is not None and new_power is not None: existing["power_kw"] = max(old_power, new_power)
        existing["sources"] = sources
        existing["attribution"] = "; ".join(attribution) or None
        existing["licence"] = "; ".join(licences) or None
        existing["data_confidence"] = "high" if len(sources) >= 2 and connector_agrees and power_agrees else "medium"
        old_stamp, new_stamp = existing.get("availability_as_of"), row.get("availability_as_of")
        if new_stamp and (not old_stamp or str(new_stamp) > str(old_stamp)):
            existing["availability"] = row.get("availability", "unknown")
            existing["availability_as_of"] = new_stamp
        elif not old_stamp:
            existing["availability"] = "unknown"
    return merged

def append_canonical_stations(path, rows):
    current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing = {row.get("id") for row in current}
    current.extend(row for row in rows if row.get("id") not in existing)
    path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    return len(current) - len(existing)

def load_bounds():
    return json.loads((REGIONAL_DIR / "city_bboxes.json").read_text(encoding="utf-8"))
