import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from .regional_fetch import bbox_for, cache_path, fetch_once
from app.regional import append_canonical_stations, normalise_connector, normalise_operator, normalise_power

REGIONAL = Path(__file__).resolve().parents[1] / "app" / "data" / "regional"

def normalise(data, state, city):
    rows = []
    now = datetime.now(timezone.utc).isoformat()
    for item in data if isinstance(data, list) else []:
        info = item.get("AddressInfo") or {}
        lat, lon = info.get("Latitude"), info.get("Longitude")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)): continue
        connectors = []
        powers = []
        for connection in item.get("Connections") or []:
            connector = connection.get("ConnectionType") or {}
            value = normalise_connector(connector.get("Title"))
            if value: connectors.append(value)
            p = normalise_power(connection.get("PowerKW"))
            if p: powers.append(p)
        row_id = item.get("ID")
        if row_id is None: continue
        provider = item.get("DataProvider") or {}
        provider_name = provider.get("Title")
        source_name = f"Open Charge Map / {provider_name}" if provider_name else "Open Charge Map"
        address = ", ".join(str(v) for v in (info.get("AddressLine1"), info.get("Town"), info.get("Postcode")) if v)
        rows.append({"id": f"ocm-{row_id}", "name": info.get("Title"), "latitude": lat, "longitude": lon,
            "type": "swap" if any("swap" in str((c.get("ConnectionType") or {}).get("Title", "")).lower() for c in item.get("Connections") or []) else "charger",
            "charging_type": None, "operator": normalise_operator((item.get("OperatorInfo") or {}).get("Title")), "address": address or None,
            "city": city, "state": state, "connector_types": sorted(set(connectors)), "connector_count": len(connectors) or None,
            "power_kw": max(powers, default=None), "operating_hours": None, "access": "unknown", "availability": "unknown",
            "availability_as_of": None, "source": "ocm", "source_name": source_name, "sources": ["ocm"],
            "verification_status": "unverified", "data_confidence": "low", "source_url": item.get("URL") or f"https://api.openchargemap.io/v3/poi/{row_id}",
            "attribution": f"{provider_name} via Open Charge Map" if provider_name else "Open Charge Map", "licence": provider.get("License"), "last_updated": now, "retrieved_at": now})
    return rows

def main():
    parser = argparse.ArgumentParser(description="Fetch city-bounded Open Charge Map data into a dated cache.")
    parser.add_argument("--state", choices=("mp", "mh", "both"), required=True)
    parser.add_argument("--city")
    args = parser.parse_args()
    from app.config import settings
    key = settings.ocm_api_key.get_secret_value() if settings.ocm_api_key else None
    agent = settings.ingest_user_agent
    if not key: raise SystemExit("Set OCM_API_KEY before fetching.")
    if not agent: raise SystemExit("Set INGEST_USER_AGENT to your named ingest client before fetching.")
    state_names = {"mp": ["Madhya Pradesh"], "mh": ["Maharashtra"], "both": ["Madhya Pradesh", "Maharashtra"]}[args.state]
    from .regional_fetch import cities_for
    configured = cities_for(args.state)
    selected = [(state, city) for state, city, _ in configured if not args.city or city.casefold() == args.city.casefold()]
    if args.city and not selected: raise SystemExit(f"City {args.city!r} is outside the selected states or not configured.")
    for state_name, city in selected:
            state_code = "mp" if state_name == "Madhya Pradesh" else "mh"
            _, bbox = bbox_for(state_code, city)
            south, west, north, east = bbox
            bounds = f"({north},{east}),({south},{west})"
            params = {"output": "json", "boundingbox": bounds, "compact": "true", "verbose": "false", "maxresults": "500"}
            target = cache_path("ocm", city, json.dumps(params, sort_keys=True))
            data = fetch_once("https://api.openchargemap.io/v3/poi/", {"X-API-Key": key, "User-Agent": agent}, params, target)
            print(f"{state_name}/{city}: fetched {len(data) if isinstance(data, list) else 'unknown'} records into {target}")
            out = REGIONAL / "charging_stations.json"
            append_canonical_stations(out, normalise(data, state_name, city))

if __name__ == "__main__": main()
