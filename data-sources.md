# EVision 2.0 — Data Sources and Ingestion Plan (India)

> **TECHNEX-26 · PS ID: R2** · Owner: **M4** (data) with **M2** (DB/API). How the backend retrieves EV vehicle and charging-point data for India from multiple websites and APIs.

**Rules in one line:** only the **backend** retrieves external data; it caches, normalises, records provenance, and serves it. The frontend never calls these sources ([`rules.md`](rules.md) §4).

---

## 1. Strategy

1. **Prefer official APIs and open data** over scraping.
2. **Multiple sources per entity** (stations, vehicles) are merged, with provenance kept for each field.
3. **Snapshot for reliability:** ingestion runs ahead of the demo and writes a committed snapshot; live refresh is optional. The demo must work offline.
4. **Never overclaim:** real-time slot availability is almost never available, so station availability is `unknown` unless a source says otherwise.
5. **Respect terms:** record the terms, licence and robots.txt check for every source in `backend/app/data/SOURCES.yaml` before automating it.

---

## 2. Source registry

### 2.1 Charging and swap points

| Source | What we get | Access | Role | Notes |
|---|---|---|---|---|
| **Open Charge Map** (OCM) | Station location, operator, connector types, power, status, data provider | REST `GET https://api.openchargemap.io/v3/poi/` with `countrycode=IN`; free API key sent as `X-API-Key` header or `key=` param | **Primary** for connectors/operators | Data carries **mixed licences** per data provider: store `DataProvider` and show attribution. `opendata=true` limits to open-licensed data. Set a custom `User-Agent`; throttle and never repeat identical queries; OCM may ban abusive callers. Status fields are *operational status*, not live slot availability. |
| **OpenStreetMap via Overpass API** | Geometry/coverage, `operator`/`brand`, `socket:*` counts and outputs, `capacity`, `fee`, `access`, vehicle tags, `charging_station:battery_swapping=yes\|only` | `POST https://overpass-api.de/api/interpreter` (OVERPASS_URL) | **Primary** for coverage and swap hints | ODbL: show "© OpenStreetMap contributors". Query **per city/bbox**, not all of India at once. Public servers are shared, so cache raw results and keep requests small. Tag completeness varies a lot. |
| **Government datasets** (data.gov.in, Ministry of Power releases, PIB annexures) | State/district/city/location-wise public charging station counts, charger types and ratings, connector counts (a Ministry of Power dataset dated Oct 2025 is listed on data portals) | Download/CSV or data.gov.in resource API (needs a data.gov.in API key; confirm per resource) | **Validation and coverage statistics**, and an address-level geocoding candidate list | Most data.gov.in EV resources are **state-wise aggregates**, not coordinates. Use them to sanity-check our counts per state and to show national context, not to place markers unless the specific dataset includes coordinates. |
| **BEE EV Yatra** (national online database of public charging stations, with tariff and availability info in its app) | Reference for cross-checks | App and portal; **we found no documented public API** | **Manual cross-check only** | Do **not** scrape the app or portal. If the team obtains official data access, add an adapter. |
| **Operator and swap-network apps** (e.g. Tata Power, Statiq, ChargeZone; swap networks such as Battery Smart, Yuma) | Live locations/availability inside their own apps | No public APIs confirmed | **Not automated** | Many of their sites appear in OCM/OSM. For swap points that don't, M4 adds a few **manual** records from public locator pages, each with `source: "manual"`, `source_url`, and `data_confidence: "low"`. |
| **Nominatim** (OSM geocoder) | Place name → lat/lon for origin/destination | `GET https://nominatim.openstreetmap.org/search` via backend `/api/geocode` | Geocoding | Public usage policy: at most **1 request/second**, a valid identifying `User-Agent`, cache results, no bulk geocoding. The backend enforces this; the frontend never calls it. |

### 2.2 Vehicle specifications

| Source | What we get | Role | Notes |
|---|---|---|---|
| **Manufacturer official pages** (Ather, TVS, Bajaj, Tata Motors, Mahindra, plus any others in the demo) | Battery capacity (kWh), certified range, charging time, charging method, connector, payload/GVW where published | **Primary** | Fetch only a small, fixed set of model pages once, honour robots.txt and terms, cache the HTML, extract fields with a per-site parser. If a page is script-rendered or disallows automated access, **enter values by hand** with `source_url` and `retrieved_at`. |
| **Auto-portal/aggregator sites** | Same fields, often more variants | **Cross-check only, no scraping** | They disagree with each other. Example from our research: the Ather Rizta 3.7 kWh certified (IDC) range appears as 159, 160 and 161 km across pages. Store each as a `conflicts` entry and treat the manufacturer page as authoritative. |
| **Government certification/eligibility lists** (e.g. certified range or eligible-models lists) | Independent cross-check of range/battery | Optional, M4 to investigate | Use only if a machine-readable list is found. |

**Certified vs real-world range.** Published range is typically an IDC/certified figure. One portal quotes a "TrueRange" of 125 km against a 159 km claimed range for the same Rizta variant (≈ 0.8). Our consumption estimate therefore uses a configurable `real_world_factor` (placeholder 0.8) when deriving `kWh/km` from certified range, and sets `consumption_basis = "derived_from_certified_range"`.

### 2.3 Other inputs

| Input | Source | Handling |
|---|---|---|
| Road distance/time/geometry | OSRM | cache + haversine fallback (see `backend.md` §8) |
| Tariffs, swap price, carbon intensity | Hand-entered with `source_url`, or Electricity Maps (API key) for carbon | Lives in `cost_config.json` as **placeholders** until verified |

---

## 3. Compliance rules (non-negotiable)

1. Every source has an entry in `SOURCES.yaml`: `name`, `url`, `access_method`, `licence`, `terms_url`, `robots_checked_on`, `rate_limit`, `attribution_text`.
2. Use an identifying User-Agent: `EVision-Hackathon/0.1 (contact: <team email>)` (set in `.env` as `INGEST_USER_AGENT`).
3. Throttle (≥ 1 s between requests to the same host unless the API allows more), retry with back-off, never loop on failures.
4. Cache raw responses to `backend/app/data/raw/<source>/<date>/…` (git-ignored) and never re-fetch what you already have.
5. No logging in to sites, no bypassing paywalls/blocks, no scraping mobile apps.
6. Keep records' licence/attribution and show it in the UI (station popup + map footer).
7. This is a prototype: no bulk redistribution of third-party data.

---

## 4. Pipeline

```mermaid
flowchart LR
    A1["OCM adapter"] --> RAW[("raw cache<br/>data/raw/")]
    A2["Overpass adapter"] --> RAW
    A3["Govt dataset adapter<br/>validation"] --> RAW
    A4["Manufacturer spec adapter"] --> RAW
    RAW --> N["Normalise<br/>schema + vocabularies"]
    N --> V["Validate<br/>ranges, required fields"]
    V --> D["Dedupe + merge<br/>confidence scoring"]
    D --> DB[("SQLite<br/>stations, vehicle_catalog")]
    D --> SNAP["Snapshot JSON<br/>data/snapshots/"]
    DB --> API["FastAPI<br/>/api/stations, /api/catalog/vehicles"]
```

### Commands
```bash
cd backend
python -m app.ingest --source ocm --city Ahmedabad
python -m app.ingest --source osm --city Ahmedabad
python -m app.ingest --source vehicles
python -m app.ingest --source all --snapshot        # writes data/snapshots/*.json
python -m app.ingest --from-snapshot                # offline load for the demo
```
The same functions run from `POST /api/admin/ingest`. `GET /api/health` reports the last ingestion time and counts.

### Adapter interface
```python
class StationAdapter(Protocol):
    name: str                                   # "ocm" | "osm" | "govt_dataset"
    def fetch(self, region: Region) -> list[dict]: ...        # raw records (cached)
    def normalize(self, raw: dict) -> StationRecord | None: ...

class VehicleSpecAdapter(Protocol):
    name: str
    def fetch(self, target: ModelTarget) -> str: ...           # raw HTML/JSON (cached)
    def parse(self, raw: str, target: ModelTarget) -> VehicleSpecRecord | None: ...
```

### Example requests

Open Charge Map (country-wide is large; filter by area and `maxresults`):
```
GET https://api.openchargemap.io/v3/poi/?output=json&countrycode=IN&maxresults=500&compact=true&verbose=false
Header: X-API-Key: <OCM_API_KEY>
```
(Use OCM's `boundingbox` parameter for a city; check its docs for the exact format.)

Overpass (one city bounding box S,W,N,E):
```
[out:json][timeout:60];
nwr["amenity"="charging_station"](S,W,N,E);
out center tags;
```

---

## 5. Canonical records

```ts
type StationRecord = {
  id: string;                    // "<source>-<source_id>" before merge; merged id keeps the best one
  name: string | null; latitude: number; longitude: number;
  type: "charger" | "swap";
  operator: string | null; brand: string | null;
  connector_types: string[];     // normalised vocabulary
  power_kw: number | null;       // max across connectors, null if unknown
  capacity: number | null;       // simultaneous vehicles, null if unknown
  vehicle_classes: ("two_wheeler" | "four_wheeler")[] | null;
  fee: boolean | null; tariff_inr_per_kwh: number | null; swap_price_inr_per_kwh: number | null;
  operational_status: "operational" | "non_operational" | "unknown";
  availability: "available" | "unavailable" | "unknown";
  availability_as_of: string | null;
  city: string | null; state: string | null;
  source: string; source_id: string; source_url: string | null;
  licence: string | null; attribution: string | null;
  retrieved_at: string; raw_hash: string;
};

type VehicleSpecRecord = {
  id: string; manufacturer: string; model: string; variant: string | null;
  category: "two_wheeler" | "four_wheeler"; subtype: string | null;
  battery_capacity_kwh: number | null; certified_range_km: number | null;
  consumption_kwh_per_km: number | null; consumption_basis: string | null;
  charging_method: string | null; connector_type: string | null; charging_power_kw: number | null;
  payload_capacity_kg: number | null;
  source_url: string; retrieved_at: string; verified: boolean;
  conflicts: { field: string; values: { source: string; value: number | string }[] }[];
};
```

---

## 6. Normalisation rules

| Topic | Rule |
|---|---|
| Connector vocabulary | Map every source's names to `contract/enums.json → connector_type`. Starter set: `type2`, `ccs2`, `chademo`, `gbt`, `bharat_ac001`, `bharat_dc001`, `leccs`, `ac_15a_socket`, `proprietary`, `other`, `unknown`. M4 checks this list against Indian standards and the data actually returned, then freezes it by H1 (it's part of the contract). |
| OSM sockets | `socket:type2` → `type2`; `socket:type2_combo` → `ccs2`; `socket:chademo` → `chademo`; power from `socket:*:output` (take the max); `capacity` is the number of simultaneous vehicles. |
| OSM swap | `charging_station:battery_swapping=yes\|only` → `type: "swap"` (or a swap flag on a mixed site). |
| Vehicle classes | OSM `motorcar`/`motorcycle` access tags and OCM connection types inform `vehicle_classes`; unknown → `null`. |
| Power | Parse strings like `22 kW`, `50;60 kW` → numbers; reject values outside 0.1–600 kW. |
| Availability | Default `unknown`. OCM operational status maps to `operational_status`; it only turns `availability` to `unavailable` when a source marks the site non-operational. **Never `available` without an explicit, timestamped real-time source.** |
| Coordinates | Must be inside India's bounding box (about lat 6–37, lon 68–98) and not `0,0`; drop otherwise. |
| Names | Trim, title-case only if the source is all-caps; missing name → `"<operator> charging point"`. |

### Dedupe and merge
- Same OCM id, or within **75 m** and (same operator **or** name similarity ≥ 0.8): treat as one station.
- Field priority: connectors/operator/status → OCM; location → OSM when it is a mapped area/node, otherwise OCM; counts/ratings → government dataset when present.
- Merged record keeps `sources[]`, the licence/attribution of **every** contributor, and `last_verified_at` = latest source timestamp.
- `data_confidence`: **high** = ≥ 2 independent sources agree on location and operator; **medium** = one reputable source with connectors and power; **low** = manual, name-only or missing connector data. Low-confidence stations are shown as such and are not preferred by the advisor when a medium/high alternative exists.

### Vehicle specs
- Parser config in `backend/app/data/vehicle_sources.yaml` (model URL, parser type, field selectors).
- `verified = true` only after a teammate compares the extracted values with the source page. Everything else is `estimated`.
- `consumption_kwh_per_km`: use the manufacturer value if published; otherwise `battery_capacity_kwh / (certified_range_km × real_world_factor)` and mark it derived.
- `payload_capacity_kg` is often unpublished for scooters: leave `null` and let the user enter it (`data_quality: "user_provided"`).

---

## 7. How the app uses the data

| Where | Data used | Display requirement |
|---|---|---|
| `GET /api/stations`, advisor, map markers | merged stations | marker style by type/compatibility; popup shows operator, connectors, power, **source**, **last verified**, attribution |
| Vehicle form "Choose from catalog" | `GET /api/catalog/vehicles` | pre-fills fields; badge `verified`/`estimated`; "certified range, not real-world" hint |
| Dashboard footer | counts and ingestion time from `/api/health` | "Data from OpenStreetMap contributors, Open Charge Map and other listed sources; as of …" |
| Analytics | government state-wise counts (optional) | context only, labelled with source and date |

---

## 8. Demo coverage

- Pick **1–3 demo cities** (configurable) and ingest their bounding boxes. Target a few dozen stations per city after dedupe, including at least a few swap points (from OSM tags or manual entries) and mixed connectors.
- Ship a committed snapshot `backend/app/data/snapshots/stations_<date>.json` and `vehicle_catalog_<date>.json` so the demo works without internet.
- Keep `stations_seed.json` (hand-made, `source: "seed"`) only as an emergency fallback if ingestion returns nothing.

---

## 9. Freshness and staleness

| Rule | Value |
|---|---|
| Stations considered stale | `last_verified_at` older than 30 days → label "Possibly outdated" |
| Vehicle catalog | label with `retrieved_at`; re-verify before the demo |
| Refresh | Manual (`/api/admin/ingest` or CLI) before the demo and after any large change; no scheduler needed |

---

## 10. Tests and acceptance

- [ ] Each demo city returns > 0 stations from at least two sources, or the shortfall is documented.
- [ ] Every stored station has `source`, `retrieved_at` and a licence/attribution (or an explicit `null` reason).
- [ ] No station has `availability = "available"` without a timestamped source field.
- [ ] Dedupe unit test: the same site from OCM and OSM becomes one record with both sources.
- [ ] Connector mapping unit tests for OCM and OSM sample records.
- [ ] Ingestion is idempotent (running twice doesn't duplicate).
- [ ] `--from-snapshot` loads with no network.
- [ ] Vehicle catalog has 10–15 models across 2W, cargo 2W and 4W; each has `source_url`, `retrieved_at`, and a verified flag.
- [ ] `SOURCES.yaml` is complete for every adapter that ran.

---

## 11. Tasks and timeline (M4, with M2)

| Hours | Task |
|---|---|
| **H0** | Register an **Open Charge Map API key** (and a data.gov.in key if needed) and put it in `.env`; choose demo cities; write `SOURCES.yaml` |
| H1–3 | OCM and Overpass adapters, raw cache, `ingestion_runs` table, first snapshot |
| H3–5 | Normalisers, connector vocabulary frozen, dedupe/merge, confidence scoring |
| H4–6:30 | `/api/stations` (with provenance) and `/api/catalog/vehicles` live; vehicle catalog of 10–15 models |
| H8–11 | Government dataset validation stats, manual swap-point entries, conflict flags, geocode cache |
| H11–13 | Station-disruption data for Scenario B, tests, final snapshot |
| H13–15 | Re-verify the vehicle catalog, refresh snapshot, update `SOURCES.yaml` |

## 12. Risks

| Risk | Mitigation |
|---|---|
| API key delay | Register at H0; use OSM-only data until the key arrives |
| Overpass timeouts or rate limits | Small per-city queries, retries with back-off, cache, snapshot |
| Sparse tags (no connectors/power) | Mark `low` confidence, fall back to OCM, advisor avoids low-confidence stations when alternatives exist |
| Manufacturer page blocks automation or changes layout | Enter values manually with `source_url`; never fabricate |
| Conflicting numbers between sources | Store `conflicts`, prefer the manufacturer page, show "certified" labels |
| Licence/attribution gaps | Keep attribution in the record and in the UI footer |
