import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
REGIONAL = DATA / "regional"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

def cities_for(state):
    config = json.loads((REGIONAL / "city_bboxes.json").read_text(encoding="utf-8"))
    states = {"mp": ["Madhya Pradesh"], "mh": ["Maharashtra"], "both": ["Madhya Pradesh", "Maharashtra"]}[state]
    return [(name, city, bbox) for name in states for city, bbox in config["cities"].get(name, {}).items()]

def bbox_for(state, city):
    found = [(name, bbox) for name, name_city, bbox in cities_for(state) if name_city.casefold() == city.casefold()]
    if not found: raise SystemExit(f"City {city!r} is not configured for {state}.")
    bbox = found[0][1]
    if not isinstance(bbox, list) or len(bbox) != 4:
        raise SystemExit(f"No reviewed bounding box for {city}; fill city_bboxes.json before fetching.")
    south, west, north, east = map(float, bbox)
    if south >= north or west >= east or not (-90 <= south <= 90 and -90 <= north <= 90 and -180 <= west <= 180 and -180 <= east <= 180):
        raise SystemExit(f"Invalid bounding box for {city}; expected [south, west, north, east].")
    return found[0][0], bbox

def cache_path(source, city, query):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    digest = hashlib.sha256(query.encode()).hexdigest()[:16]
    target = DATA / "raw" / source / day / f"{city.lower().replace(' ', '-')}-{digest}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    return target

def fetch_once(url, headers, params, target):
    if target.exists():
        print(f"Cached identical query; skipped: {target}")
        return json.loads(target.read_text(encoding="utf-8"))
    source_root = target.parent.parent
    prior = list(source_root.glob(f"*/{target.name}"))
    if prior:
        print(f"Identical query already cached on an earlier date; skipped: {prior[0]}")
        return json.loads(prior[0].read_text(encoding="utf-8"))
    if os.getenv("REGIONAL_TERMS_REVIEWED") != "1":
        raise SystemExit("Review source terms and attribution, add the source to app/data/SOURCES.yaml, then set REGIONAL_TERMS_REVIEWED=1.")
    sources = (DATA / "SOURCES.yaml").read_text(encoding="utf-8")
    if "terms_url: null" in sources:
        raise SystemExit("SOURCES.yaml still has unreviewed terms_url fields; complete source review first.")
    error = None
    for attempt in range(4):
        try:
            response = httpx.get(url, headers=headers, params=params, timeout=75)
            response.raise_for_status()
            time.sleep(1.0)
            target.write_text(response.text, encoding="utf-8")
            return response.json()
        except Exception as exc:
            error = exc
            if attempt < 3: time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"Fetch failed after retries: {error}")
