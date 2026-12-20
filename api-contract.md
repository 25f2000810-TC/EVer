# EVer — API Contract v1.0

> **TECHNEX-26 · PS ID: R2** · Human-readable companion to `contract/openapi.json` (the generated source of truth). Rules for changing it are in [`rules.md`](rules.md).

Shared enum values live in `contract/enums.json`. TypeScript types are **generated** from `openapi.json`; the snippets below are for explanation only.

---

## 1. Conventions

| Topic | Rule |
|---|---|
| Base | `/api`, JSON only, UTF-8 |
| Naming | `snake_case` keys; lowercase `snake_case` enum values |
| Percent | `*_percent` = number **0–100** on the wire |
| Units | km, kWh, kW, kg, minutes, ₹ (`_inr`), grams CO₂ (`_g`) |
| Time | ISO 8601 with offset, e.g. `2026-12-19T09:00:00+05:30` |
| Coordinates | `{ "latitude": n, "longitude": n }` objects |
| Geometry | GeoJSON `LineString`, `[longitude, latitude]` |
| IDs | integers for vehicles, deliveries, optimizations, users; **strings** for stations/catalog (`ocm-12345`, `osm-node-678`, `seed-007`) |
| Null | keys always present; unknown = `null` |
| Lists | `{ "items": [], "count": 0 }` |
| Auth | `Authorization: Bearer <token>` |
| Version | response header `X-API-Version: 1.0` |

---

## 2. Shared types

```ts
type LatLng = { latitude: number; longitude: number; label: string | null };

type VehicleCategory = "two_wheeler" | "three_wheeler" | "four_wheeler";
type VehicleSegment = "two_wheeler" | "three_wheeler" | "four_wheeler" | "commercial";
type VehicleSubtype  = "scooter" | "motorcycle" | "cargo_two_wheeler" | "car" | "van" | "other";
type VehicleAvailability = "available" | "in_use" | "charging" | "maintenance";
type ChargingMethod  = "plug_in" | "swap" | "other";
type DataQuality     = "verified" | "estimated" | "user_provided";
type DataSource      = "live" | "cached" | "demo";       // how the backend produced a response
type StationAvailability = "available" | "unavailable" | "unknown";
type Priority  = "normal" | "high" | "urgent";
type Objective = "balanced" | "distance" | "time" | "energy" | "battery_wear";
type ResultStatus = "success" | "partial" | "infeasible";

type Vehicle = {
  id: number;
  display_name: string;
  registration_no: string | null;
  manufacturer: string | null;
  model: string | null;
  category: VehicleCategory;
  subtype: VehicleSubtype | null;
  battery_capacity_kwh: number;
  current_soc_percent: number;            // 0–100
  soh_percent: number | null;             // 0–100
  range_km: number | null;
  consumption_kwh_per_km: number | null;
  payload_capacity_kg: number;
  charging_method: ChargingMethod | null;
  connector_type: string | null;          // value from enums.connector_type
  charging_power_kw: number | null;
  swap_compatible: boolean;
  swap_network: string | null;
  availability: VehicleAvailability;
  data_quality: DataQuality;
  catalog_id: string | null;
  source_url: string | null;
  segment: VehicleSegment | null;
};

type Station = {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  type: "charger" | "swap";
  operator: string | null;
  connector_types: string[];              // enums.connector_type
  power_kw: number | null;
  tariff_inr_per_kwh: number | null;
  swap_price_inr_per_kwh: number | null;
  swap_networks: string[];
  availability: StationAvailability;      // "unknown" unless a source says otherwise
  availability_as_of: string | null;
  source: "ocm" | "osm" | "govt_dataset" | "manual" | "seed";
  sources: string[];                      // all sources merged into this record
  data_confidence: "high" | "medium" | "low";
  last_verified_at: string | null;
  attribution: string | null;             // text the UI must show, e.g. "© OpenStreetMap contributors"
  city: string | null;
  state: string | null;
  address?: string | null; charging_type?: "ac" | "dc" | "swap" | null;
  connector_count?: number | null; operating_hours?: string | null;
  access?: "public" | "restricted" | "unknown" | null; source_url?: string | null;
  connector_compatible?: boolean | null; verification_status?: string | null;
};

type ChargingStop = {
  station_id: string;
  name: string;
  latitude: number;
  longitude: number;
  type: "charger" | "swap";
  operator: string | null;
  connector_types: string[];
  connector_compatible: boolean | null;   // null = unknown
  availability: StationAvailability;
  availability_as_of: string | null;
  source: Station["source"];
  detour_km: number | null;
  estimated_charge_minutes: number | null;   // swap time for swap stops
  soc_arrival_percent: number | null;
  soc_departure_percent: number | null;
};

type AdvisorOption = {
  type: "continue" | "charge" | "swap";
  station_id: string | null;
  feasible: boolean;
  reject_reason_code: string | null;
  reject_reason: string | null;
  detour_km: number;
  added_time_minutes: number;
  energy_kwh: number;
  energy_inr: number;
  wear_inr: number;
  time_inr: number;
  late_penalty_inr: number;
  total_inr: number;
  co2_g: number;
  stranding_risk: number | null;          // probability 0–1
  trust_score: number | null;
  trust_status: string | null;
  trust_penalty_inr: number;
  objective_inr: number | null;           // includes station trust penalty used for selection
  relative_wear_score: number | null;     // heuristic proxy, not measured degradation
  tariff_inr_per_kwh: number | null;
};

type EnergyAdvisor = {
  required: boolean;
  chosen: "continue" | "charge" | "swap" | null;
  options: AdvisorOption[];
  assumptions_version: string;
};

type Ledger = {                           // "true cost" of the route, in ₹
  energy_inr: number; wear_inr: number; time_inr: number;
  late_penalty_inr: number; total_inr: number; co2_g: number;
  assumptions_version: string;            // placeholder-assumption set used
};

type RouteBlock = {
  distance_km: number;
  duration_minutes: number;
  geometry: { type: "LineString"; coordinates: [number, number][] } | null;
  geometry_source: "osrm" | "cache" | "straight_line" | "none";
  distance_source: "osrm" | "cache" | "estimated";
};

type EnergyBlock = {
  estimated_kwh: number;
  start_soc_percent: number;
  arrival_soc_percent: number | null;
  reserve_soc_percent: number;
  reserve_satisfied: boolean;
};

type BatteryLifeBlock = {
  relative_wear_score: number;            // relative optimisation score, NOT % degradation
  wear_cost_inr: number | null;
  explanation: string;
  is_heuristic: true;
};

type VehicleRanking = {
  vehicle_id: number;
  rank: number | null;                    // null when infeasible
  score: number | null;                   // suitability 0–100, not a calibrated probability
  feasible: boolean;
  reason_codes: string[];                 // enums.reason_code
  reasons: string[];                      // human-readable, same order
  total_inr: number | null;
  relative_wear_score: number | null;
};
```

`reason_code` values: `PAYLOAD_TOO_HEAVY`, `NO_BATTERY_RANGE`, `DEADLINE_MISSED`, `NO_COMPATIBLE_STATION`, `VEHICLE_UNAVAILABLE`, `CONNECTOR_INCOMPATIBLE`, `BELOW_RESERVE`, `STRANDING_RISK_TOO_HIGH`.

Suitability `S` is explanation/ranking only, never a solver objective: `S = 0.25B + 0.25P + 0.25E + 0.15T + 0.10C`, with every component on a 0–100 scale. `B` is battery margin after reserve; `P` is payload fit and penalizes heavy over-sizing; `E` is energy efficiency relative to the fleet best; `T` is deadline slack; `C` is charging compatibility.

---

## 3. Endpoints

### 3.1 Health and capabilities
`GET /api/health`
```ts
{
  status: "ok";
  api_version: "1.0";
  capabilities: {
    auth: boolean; catalog: boolean; geocode: boolean; route_recommend: boolean;
    fleet_optimize: boolean; whatif: boolean; breakeven: boolean; osrm: boolean;
    regional_data: boolean;
  };
  data: {
    stations_count: number; stations_last_ingested_at: string | null;
    catalog_count: number; catalog_last_ingested_at: string | null;
  };
  config_version: string;
}
```
The frontend uses `capabilities` to decide, per feature, between live data and a labelled mock.
`GET /api/health` is a lightweight liveness response. `GET /api/ready` checks the configured database and returns `{ status: "ready", database: "ok" }`; database failures use the standard error envelope.

### 3.2 Auth and profile
| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/auth/register` | `{ full_name, email, password }` | `201 { user, access_token, token_type: "bearer" }` |
| POST | `/api/auth/login` | `{ email, password }` | `{ user, access_token, token_type }` |
| GET | `/api/auth/me` | — | `{ user }` |
| POST | `/api/auth/logout` | — | `204` |
| GET / PUT | `/api/profile` | `{ organization_name?, phone?, city?, fleet_role?, depot?: LatLng, onboarding_completed? }` | profile |

```ts
type User = { id: number; full_name: string; email: string; onboarding_completed: boolean; is_demo: boolean; role: "user" | "admin" };
```
Passwords require at least eight characters, contain a letter and a number at registration, and are limited to bcrypt's 72-byte input bound. JWTs expire according to `TOKEN_MINUTES`; clients can sign in again after expiry. Repeated failed logins are rate limited. Production requires a strong JWT secret and PostgreSQL. Vehicles, deliveries and optimizations are scoped to the signed-in user.

Public routes: `GET /api/health`, `GET /api/ready`, `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/catalog/vehicles`, `GET /api/stations` and station detail reads, and `GET /api/geocode`. Every other route requires a bearer token.

### 3.3 Vehicles
| Method | Path | Notes |
|---|---|---|
| GET | `/api/vehicles` | `{ items: Vehicle[], count }` |
| POST | `/api/vehicles` | body = `Vehicle` without `id`; `422` with `fields` on bad input |
| GET / PATCH / DELETE | `/api/vehicles/{id}` | `DELETE` → `409 CONFLICT` if on an active job |

### 3.4 Vehicle catalog (ingested specs, used to pre-fill the form)
`GET /api/catalog/vehicles?manufacturer=&category=&q=&segment=&state_available=&verified=&min_range_km=&min_battery_kwh=&sort=`
```ts
type CatalogVehicle = {
  id: string; manufacturer: string; model: string; variant: string | null;
  category: VehicleCategory; subtype: VehicleSubtype | null;
  battery_capacity_kwh: number; certified_range_km: number | null;
  consumption_kwh_per_km: number | null; consumption_basis: "manufacturer" | "derived_from_certified_range" | null;
  charging_method: ChargingMethod | null; connector_type: string | null; charging_power_kw: number | null;
  payload_capacity_kg: number | null;
  verified: boolean; source_url: string; retrieved_at: string;
  conflicts: { field: string; values: { source: string; value: number | string }[] }[];
  segment: VehicleSegment | null; state_available: string[]; city_available: string[];
};
```
Certified (e.g. IDC) range is **not** real-world range; the UI labels it as certified.

### 3.5 Deliveries
```ts
type Delivery = {
  id: number; destination: LatLng; payload_kg: number;
  priority: Priority; deadline_at: string | null; service_minutes: number;
  status: "pending" | "assigned" | "done";
};
```
`GET/POST /api/deliveries`, `DELETE /api/deliveries/{id}`.

### 3.6 Stations
| Method | Path | Notes |
|---|---|---|
| GET | `/api/stations?lat=&lon=&radius_km=&type=&connector=&min_confidence=&limit=&state=&city=&operator=&charging_type=&min_power_kw=&connectors_min=&access=&compatible_with_vehicle_id=` | `{ items: Station[], count, data_as_of }`; compatibility is true/false/null (null means connector data is unknown) |
| GET | `/api/stations/{id}` | one `Station` |
| PATCH | `/api/stations/{id}` | `{ availability: "unavailable" \| "available" \| "unknown" }` — a **demo override** used for Scenario B; flagged in the response as `overridden: true` |

### 3.7 Geocoding (frontend must use this, not Nominatim directly)
`GET /api/geocode?q=Ahmedabad%20Railway%20Station` →
`{ items: { label, latitude, longitude, source: "nominatim" | "cache" | "seed" }[] }`.
Results are cached by the backend. If the service is limited, the frontend falls back to manual lat/lon entry.

### 3.8 Single-route recommendation (primary dashboard flow)
`POST /api/route/recommend`
```ts
type RouteRecommendRequest = {
  origin: LatLng; destination: LatLng;
  payload_kg: number | null; priority: Priority; deadline_at: string | null;
  reserve_soc_percent: number | null;     // null → backend default
  vehicle_ids: number[] | null;           // null → all of the user's available vehicles
  objective: Objective;
  mode: "ever" | "compare";            // compare also returns the Standard result
  allow_charging_stops: boolean;
};

type RouteRecommendResponse = {
  optimization_id: number;
  status: ResultStatus;
  data_source: DataSource;
  recommended_vehicle_id: number | null;
  suitability_score: number | null;
  route: RouteBlock | null;
  energy: EnergyBlock | null;
  battery_life: BatteryLifeBlock | null;
  energy_advisor: EnergyAdvisor | null;
  ledger: Ledger | null;
  charging_stops: ChargingStop[];
  nearby_stations: (Station & { connector_compatible: boolean | null })[];
  vehicle_rankings: VehicleRanking[];
  explanation: string[];                  // short "why this vehicle"
  comparison: {
    standard_vehicle_id: number | null; ever_vehicle_id: number | null; changed: boolean;
    delta_total_inr: number | null; delta_relative_wear: number | null; delta_minutes: number | null;
    explanations: string[];
  } | null;
  warnings: string[];
};
```
`status: "infeasible"` is a normal `200` response: `recommended_vehicle_id` is `null` and every ranking explains why.

This single-route trip starts at `origin`; energy is calculated one way from origin to destination. State this assumption in `explanation` and/or `warnings`.
In `mode: "compare"`, Standard selects the feasible vehicle minimizing the requested distance/time/energy objective without a wear term; EVer uses the same base objective plus wear (5× wear for `battery_wear`). The response route and rankings use the EVer selection, and `comparison` reports the ledger difference between the separately selected Standard and EVer vehicles. Its deltas follow the same EVER minus STANDARD convention as fleet comparison. If both modes select the same vehicle, those one-way ledger deltas are correctly zero. `vehicle_ids` restricts both selections and the per-vehicle rankings; a UI selection must send the selected ID to this field to recalculate that vehicle's route report.

### 3.9 Fleet optimization (multiple deliveries)
`POST /api/optimize`
```ts
type OptimizeRequest = {
  depot: LatLng; delivery_ids: number[];
  mode: "standard" | "ever" | "compare";
  objective: Objective;
  reserve_soc_percent: number | null;
  allow_charging_stops: boolean;
  shift_start_at: string | null;
  max_solve_seconds: number | null;       // default 8
};

type RouteResult = {                      // one vehicle's route; reuses the shared blocks
  vehicle_id: number; delivery_ids: number[];
  route: RouteBlock; energy: EnergyBlock; battery_life: BatteryLifeBlock;
  energy_advisor: EnergyAdvisor | null; ledger: Ledger;
  charging_stops: ChargingStop[];
  stops: { type: "depot" | "delivery" | "charge" | "swap"; ref_id: string | null;
           latitude: number; longitude: number; eta_minutes: number;
           soc_arrival_percent: number | null; soc_departure_percent: number | null }[];
  suitability_score: number | null; explanation: string[];
};

type FleetResult = {
  summary: { vehicles_used: number; deliveries_assigned: number; distance_km: number;
             energy_kwh: number; duration_minutes: number; relative_wear_score: number;
             total_inr: number; co2_g: number };
  routes: RouteResult[];
  unassigned: { delivery_id: number; reason_codes: string[]; reasons: string[] }[];
};

type OptimizeResponse = {
  optimization_id: number; status: ResultStatus; data_source: DataSource;
  matrix_source: "osrm" | "cache" | "haversine";
  results: { standard?: FleetResult; ever?: FleetResult };
  comparison: { delta_total_inr: number; delta_relative_wear: number; delta_minutes: number;
                changed_vehicle_ids: number[]; explanations: string[] } | null;
  warnings: string[];
};
```
Every `comparison` delta is **EVER minus STANDARD**: `delta_total_inr = ever.total_inr - standard.total_inr`, `delta_relative_wear = ever.relative_wear_score - standard.relative_wear_score`, and `delta_minutes = ever.duration_minutes - standard.duration_minutes`. A negative value means EVer has a lower value for that measure (cheaper, less relative wear, or shorter); a positive value means EVer has a higher value. The human-readable explanations use the same direction.
Fleet routes start and end at the depot; route distance, duration, and energy include the return leg.
Also `GET /api/optimize/{id}` returns the stored `OptimizeResponse`.

### 3.10 Break-even and what-if
`GET /api/advisor/breakeven?vehicle_id=&km_min=40&km_max=200`
```ts
{ vehicle_id: number; km: number[]; charge_inr_per_km: number[]; swap_inr_per_km: number[];
  crossover_km: number | null; assumptions_version: string }
```
`POST /api/whatif`
```ts
{ base_optimization_id: number;
  mutations: (
    | { type: "set_vehicle"; vehicle_id: number; current_soc_percent?: number; soh_percent?: number }
    | { type: "station_unavailable"; station_id: string }
    | { type: "add_delivery"; destination: LatLng; payload_kg: number; priority: Priority; deadline_at: string | null }
    | { type: "scale_payload"; factor: number }
  )[] }
```
Response = `OptimizeResponse` (or `RouteRecommendResponse` for a single-route base) plus `diff: { changed_vehicle_ids: number[]; delta_total_inr: number; delta_minutes: number; notes: string[] }`. It runs on a copy; the live data is not changed.

### 3.11 Analytics and admin
| Method | Path | Notes |
|---|---|---|
| GET | `/api/analytics/fleet` | fleet, energy, battery utilization, charging efficiency and infrastructure metrics from the latest stored EVer run and schedule |
| POST | `/api/admin/reset` | restore only the demo user's data and seeded stations/catalog; never delete or modify other users' data |
| POST | `/api/admin/ingest` | `{ sources: ("ocm" | "osm" | "regional_json")[], region: { state?: "mp" | "mh" | "both"; city?: string } }`; responds `202` with a persistent `job_id` and status |
| GET | `/api/admin/ingest/status` | latest 100 persisted ingestion jobs, including status, source list, completion time, error and import report |
| GET / PUT | `/api/config` | cost assumptions (`config_version` changes on update) |

The fleet analytics response adds `as_of`, `data_source`, `basis: { optimization_id, schedule_id }`, `fleet`, `energy`, `battery_utilization`, `charging_efficiency`, `infrastructure`, and `warnings`, retaining the original dashboard fields for compatibility. Route-derived metric fields are null when no optimization is stored; `basis` IDs are null when their corresponding source records do not exist. Buckets are `[0,20)`, `[20,40)`, `[40,60)`, `[60,80)`, and `[80,100]` percent. `equivalent_cycles` is route kWh divided by usable battery kWh. `charging_efficiency.definition` names the schedule cost-per-kWh, off-peak energy share, charger-minutes utilization, session-duration charging idle proxy, and peak-load-to-site-limit calculations.

### 3.12 Depot charging schedule
`POST /api/charging/schedule` (bearer token required) accepts:
```ts
{ optimization_id: number | null; window_start_at: string | null; window_end_at: string | null;
  charger_count: number | null; charger_kw: number | null; site_power_limit_kw: number | null;
  target_soc_percent: number | null; slot_minutes: number; mode: "uncoordinated" | "coordinated" | "compare" }
```
Defaults are 18:00 today to 06:00 the next day in `+05:30`, 15-minute slots, and demo charger/site values from `cost_config.json`. With an optimization ID, the planner uses each EVer route's end SoC and route energy as the next-day energy estimate; without one it uses current SoC and 60% of usable capacity. Null target SoC is a clamped heuristic. Swap-only and maintenance vehicles appear in `unscheduled` with a skip reason.

Response: `{ schedule_id, status: "success" | "partial", data_source, assumptions_version, results, comparison, warnings }`. Each `ScheduleResult` has `sessions`, `load_profile`, `unscheduled`, and `summary`. Coordinated planning uses a tariff-aware greedy slot search with a one-slot improvement pass and a just-in-time heuristic. `GET /api/charging/schedule/{id}` returns the saved response for its owner. `/api/health.capabilities.charging_schedule` is true.

Scenario E in protected `GET /api/scenarios` includes a `charging_schedule_request` for the overnight compare flow. Depot charger count, charger power, site power limit, cost and tariff parameters are placeholders in `backend/app/data/cost_config.json`.

Regional collection is offline-first: city-bounded OCM/Overpass fetchers cache raw responses and human-entered CSV inboxes carry official specs, dealer, manufacturer and government sources. The ingest endpoint persists queued/running/completed jobs and runs provider fetches plus validated file imports in a single background worker. Fetches remain blocked until source terms and city bounds are reviewed. Use `python -m app.ingest_regional --dry-run` to validate local files. Health reports `regional_data` capability. Dataset files remain empty until sourced records are provided.

### 3.13 Regional discovery (public GET)
| Path | Response |
|---|---|
| `/api/manufacturers?state=` | Manufacturer records with segments, source URL and state presence |
| `/api/dealers?state=&city=&manufacturer=&category=&q=&lat=&lon=&radius_km=&page=&page_size=` | `{ items, count, page, page_size, data_as_of }`; radius needs user-supplied coordinates |
| `/api/dealers/{id}` | One dealer with provenance |
| `/api/gov-sources?state=&topic=` | Government source records with publisher, publication date, status and URL |
| `/api/regional/coverage` | State and city station/dealer/model counts with verified/unverified splits |

`GET /api/scenarios` includes `depot_presets`. Jabalpur is the existing default. The Nagpur depot preset appears only after the reviewed Nagpur city bounding box is configured, and its coordinate is derived from that box's centre.

---

## 4. Error envelope

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Check the highlighted fields.",
             "fields": { "current_soc_percent": "must be between 0 and 100" },
             "request_id": "a1b2c3" } }
```
Codes and UI behaviour are in `rules.md` §11.

---

## 5. Labelling fields the UI must show

| Field | Meaning | Required UI treatment |
|---|---|---|
| `data_source = "demo"` | seeded/sample result | "Demo data" badge |
| `data_quality` | `verified` / `estimated` / `user_provided` | small badge on vehicle fields |
| `battery_life.is_heuristic` | wear is a relative proxy | text "Relative wear score (heuristic, not measured degradation)" |
| `ledger.assumptions_version` | cost placeholders in use | tooltip "Based on prototype assumptions" |
| `Station.availability = "unknown"` | no real-time info | show **Unknown**, never Available |
| `Station.source`, `last_verified_at`, `attribution`, `licence` | provenance and provider terms | shown in the station popup |
| `route.geometry_source` | `straight_line`/`none` means no road geometry | show "Road route unavailable", don't pretend |
| `route.distance_source = "estimated"` | haversine fallback | "Estimated distance" badge |

---

## 6. Versioning

`1.0` is frozen at **H1**. Additive changes bump the minor (`1.1`); breaking changes need agreement (rules.md §5). Every change is logged in `contract/CHANGELOG.md`.
