import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from .regional_fetch import bbox_for, cache_path, fetch_once
from app.regional import append_canonical_stations, normalise_connector, normalise_operator, normalise_power

REGIONAL = Path(__file__).resolve().parents[1] / "app" / "data" / "regional"

def normalise(data, state, city):
    rows=[]; now=datetime.now(timezone.utc).isoformat()
    for item in data.get("elements", []):
        tags=item.get("tags") or {}; center=item.get("center") or item
        lat,lon=center.get("lat"),center.get("lon")
        if lat is None or lon is None: continue
        connectors=[]; powers=[]
        for key,value in tags.items():
            if key.startswith("socket:") and key.count(":") == 1:
                socket=key.split(":",1)[1]
                connector=normalise_connector(socket.replace("_", " "))
                if connector: connectors.append(connector)
            if key.endswith(":output"):
                power=normalise_power(value)
                if power: powers.append(power)
        swap=tags.get("charging_station:battery_swapping") in ("yes", "only")
        typ=item.get("type", "node")
        rows.append({"id":f"osm-{typ}-{item['id']}","name":tags.get("name"),"latitude":lat,"longitude":lon,
            "type":"swap" if swap else "charger","charging_type":None,"operator":normalise_operator(tags.get("operator")),
            "address":", ".join(v for v in (tags.get("addr:street"),tags.get("addr:city"),tags.get("addr:postcode")) if v) or None,
            "city":city,"state":state,"connector_types":sorted(set(connectors)),"connector_count":int(tags["capacity"]) if str(tags.get("capacity", "")).isdigit() else None,
            "power_kw":max(powers,default=None),"operating_hours":tags.get("opening_hours"),"access":tags.get("access") if tags.get("access") in ("public","restricted") else "unknown",
            "availability":"unknown","availability_as_of":None,"source":"osm","source_name":"OpenStreetMap","sources":["osm"],
            "verification_status":"unverified","data_confidence":"low","source_url":f"https://www.openstreetmap.org/{typ}/{item['id']}",
            "attribution":"© OpenStreetMap contributors","licence":"ODbL-1.0","last_updated":now,"retrieved_at":now})
    return rows

def main():
    parser = argparse.ArgumentParser(description="Fetch a city bounding box from Overpass into a dated cache.")
    parser.add_argument("--state", choices=("mp", "mh", "both"), required=True)
    parser.add_argument("--city")
    args = parser.parse_args()
    import os
    agent = os.getenv("INGEST_USER_AGENT")
    if not agent: raise SystemExit("Set INGEST_USER_AGENT to your named ingest client before fetching.")
    from .regional_fetch import cities_for
    states = {"mp": ["Madhya Pradesh"], "mh": ["Maharashtra"], "both": ["Madhya Pradesh", "Maharashtra"]}[args.state]
    configured = cities_for(args.state)
    selected = [(state, city) for state, city, _ in configured if not args.city or city.casefold() == args.city.casefold()]
    if args.city and not selected: raise SystemExit(f"City {args.city!r} is outside the selected states or not configured.")
    for state_name, city in selected:
            state_code = "mp" if state_name == "Madhya Pradesh" else "mh"
            _, bbox = bbox_for(state_code, city)
            south, west, north, east = bbox
            query = f'[out:json][timeout:60];(nwr["amenity"="charging_station"]({south},{west},{north},{east});nwr["charging_station:battery_swapping"~"^(yes|only)$"]({south},{west},{north},{east}););out center tags;'
            target = cache_path("osm", city, query)
            data = fetch_once("https://overpass-api.de/api/interpreter", {"User-Agent": agent}, {"data": query}, target)
            print(f"{state_name}/{city}: fetched {len(data.get('elements', []))} records into {target}")
            out=REGIONAL / "charging_stations.json"
            append_canonical_stations(out,normalise(data,state_name,city))

if __name__ == "__main__": main()
