# EVision 2.0 — Backend

> **TECHNEX-26 · PS ID: R2** · Owners: **M1** (core, optimizer, advisor), **M2** (API, DB), **M4** (data, OSRM, scenarios)

---

## 1. Tech stack

| Area | Choice | Notes |
|---|---|---|
| Language | Python 3.11 | |
| API | FastAPI + Uvicorn | Swagger UI at `/docs` is our API testing tool |
| Validation | Pydantic v2 | Schemas in `schemas.py` |
| ORM / DB | SQLAlchemy 2.x + SQLite | `Base.metadata.create_all`, no migrations in 16 h |
| Optimization | `ortools` (RoutingModel) | |
| Numerics | NumPy | Monte Carlo risk, curves |
| HTTP client | `httpx` | OSRM only; station/catalog records are seed JSON in Phase 1 |
| Testing | `pytest` | unit tests for core, golden test for Scenario A |
| Config | JSON files + `.env` | Pin versions in `requirements.txt` |

### `requirements.txt` (pin versions after first install)
```
fastapi
uvicorn[standard]
pydantic
sqlalchemy
ortools
numpy
httpx
pytest
python-dotenv
```

### Run
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
python -m pytest -q
```
CORS: read `CORS_ORIGINS` from `.env` (comma-separated). Default in `.env.example`: `http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173` (Vite dev and Vite preview).

Optional static hosting: if `frontend/dist` exists (with `index.html`), the app serves it at `/` with an SPA fallback to `index.html`. All `/api/*` routes, `/docs` and `/openapi.json` stay active, and unknown `/api/*` paths return the JSON error envelope. If `frontend/dist` does not exist, the app skips static hosting silently.

---

## 2. Folder structure

```
backend/
├── app/
│   ├── main.py            app, CORS, router include, startup seed check
│   ├── config.py          loads cost_config.json, env vars
│   ├── db.py              engine, SessionLocal, get_db
│   ├── models.py          SQLAlchemy models
│   ├── schemas.py         Pydantic request/response models
│   ├── api/
│   │   ├── vehicles.py  deliveries.py  stations.py
│   │   ├── optimize.py  whatif.py  advisor.py
│   │   ├── analytics.py admin.py
│   ├── core/
│   │   ├── energy.py      trip energy, usable capacity, feasibility
│   │   ├── battery.py     DoD, wear W, ₹ conversion
│   │   ├── suitability.py score S (explanations)
│   │   ├── advisor.py     continue / charge / swap decision
│   │   ├── risk.py        stranding probability
│   │   └── carbon.py      gCO2 per kWh, ledger
│   ├── optimizer/
│   │   ├── matrix.py      distance/time matrices
│   │   ├── solver.py      OR-Tools model
│   │   ├── postprocess.py SoC simulation, advisor insertion, re-solve loop
│   │   └── compare.py     Standard vs EVision diff
│   ├── services/
│   │   ├── osrm.py  stations_sync.py  seed.py
│   └── data/
│       ├── ev_catalog.json  stations_seed.json  cost_config.json
│       ├── demo_scenarios.json  osrm_cache.json
├── tests/
└── requirements.txt
```

---

## 3. Database schema (SQLite)

State (current fleet) is stored separately from static specs, and every run stores an input snapshot.

| Table | Columns |
|---|---|
| `users` | id, full_name, email, password_hash, is_demo, onboarding_completed |
| `profiles` | user_id, organization_name, phone, city, fleet_role, depot (coordinates), onboarding fields |
| `vehicles` | id, user_id, display_name, registration_no, brand, model, category, subtype, battery_kwh, soc (0–1), soh (0–1), range_km, consumption_kwh_km, payload_kg, connector_type, charging_method, max_charge_kw, swap_compatible, swap_network, availability, data_quality, catalog_id, source_url |
| `deliveries` | id, user_id, dest_lat, dest_lon, payload_kg, priority (normal/high/urgent mapped to 1/2/3), deadline_min (minutes from shift start), service_min, status, pickup_lat/lon (optional, default depot) |
| `stations` | id, name, lat, lon, type (`charger`/`swap`), operator, connector_types (JSON list), power_kw, tariff_inr_per_kwh, swap_price_inr_per_kwh, swap_networks (JSON list), availability_status, availability_as_of, source, sources (JSON), data_confidence, attribution, city, state, last_verified_at |
| `vehicle_catalog` | id, normalized vehicle specification fields, subtype, source_url and provenance |
| `geocode_cache` | query key, result JSON, source and expiry/freshness metadata |
| `optimization_runs` | id, user_id, request snapshot, result JSON, created_at |
| `optimization_runs` | id, created_at, mode, objective_profile, input_snapshot (JSON), result_json, objective_value, total_distance_km, total_energy_kwh, total_time_min, total_cost_inr, total_co2_g, vehicles_used, status |
| `assignments` | id, run_id, mode, vehicle_id, delivery_ids (JSON), distance_km, energy_kwh, time_min, wear_rel, wear_inr, cost_inr, co2_g, suitability_score, charging_required |
| `route_stops` | id, assignment_id, stop_order, stop_type (`depot`/`delivery`/`charge`/`swap`), ref_id, lat, lon, eta_min, soc_arrival, soc_departure |
| `advisor_decisions` | id, assignment_id, leg_index, chosen_type, station_id, options_json, chosen_total_inr, stranding_risk |

Conventions: SoC and SoH are **decimals 0–1** everywhere in the backend (the UI shows percent). Every external-data row carries `source` and a timestamp.

---

## 4. Configuration — `cost_config.json`

> **All values below are placeholders for the demo, not verified figures.** Replace with sourced values and keep the `config_version` field.

```json
{
  "config_version": "demo-0.1",
  "reserve_soc": 0.15,
  "hard_floor_soc": 0.05,
  "charge_target_soc": 0.80,
  "swap_soc_after": 0.95,
  "charge_effective_power_factor": 0.8,
  "swap_time_min": 3,
  "tariff_inr_per_kwh": {"offpeak": 6.0, "standard": 8.0, "peak": 10.0},
  "tariff_hours": {"offpeak": [22, 6], "peak": [18, 22]},
  "swap_price_inr_per_kwh": 34.0,
  "pack_cost_inr_per_kwh": 12000,
  "rated_equivalent_cycles": 1500,
  "c_dist_inr_per_km": 1.0,
  "c_time_inr_per_min": 2.0,
  "idle_cost_inr_per_min": 2.0,
  "late_penalty_inr_per_min": 10.0,
  "wear": {"a": 2.0, "b": 3.0},
  "load_factor_k": 0.20,
  "consumption_sigma": 0.15,
  "stranding_risk_threshold": 0.05,
  "carbon_g_per_kwh": {"default": 700},
  "circuity_factor": 1.3,
  "speed_kmph": {"2W": 25, "cargo2W": 22, "4W": 28}
}
```
Swap price ₹34/kWh is the ICCT base case quoted in the SBI newsletter; treat it as an assumption. Carbon intensity must be replaced with an official or API-sourced value.

---

## 5. Core formulas (M1)

All units: km, kWh, minutes, ₹.

```
Usable capacity    C_usable = C_nominal × SoH
Load factor        L = 1 + k × (payload / payload_capacity)          k = 0.20
Trip energy        E = D × e_v × L × M                                M = 1 in v1
Remaining          C_rem = C_usable × SoC − E
Feasible           C_rem ≥ C_usable × reserve_soc
Depth of discharge DoD = E / C_usable
Relative wear      W = E × [1 + a(1 − SoH) + b × DoD²]               (relative score)
Wear in ₹          wear_₹ = W × (pack_cost_₹_per_kWh / rated_cycles)
Energy in ₹        energy_₹ = E × tariff(hour)
Time in ₹          time_₹ = minutes × c_time
CO2                co2_g = E × carbon_g_per_kwh(hour)
Charge time        T_charge = E_required / (min(station_kW, vehicle_kW) × power_factor) × 60
Suitability        S = 0.25B + 0.25P + 0.25E + 0.15T + 0.10C         (0–100, explanations only)
```

Never present `W` as % degradation. The UI label is "Relative battery wear score".

### Stranding risk (`risk.py`)
Sample `M ~ Normal(1, σ)` (σ = `consumption_sigma`, e.g. 500 samples, fixed seed). Risk = share of samples where `E × M` would take the battery below `hard_floor_soc`. A "continue" option is allowed only if risk ≤ `stranding_risk_threshold`.

---

## 6. Optimizer (M1)

### Integer scaling for OR-Tools
Distance in metres, time in whole minutes, energy in Wh, cost in paise (₹ × 100).

### Model
1. Build `dist_km[i][j]` and `time_min[i][j]` (see §8). Index 0 = depot.
2. Per-vehicle arc cost callback (`SetArcCostEvaluatorOfVehicle`):
   - Standard: `c_dist·km + c_time·min + energy_₹`
   - EVision: add `wear_inr_arc = E_arc × [1 + a(1−SoH) + b·δ²] × pack/rated_cycles`, with per-vehicle `δ = clamp(estimated_route_energy / C_usable, 0.1, 0.9)` from a quick route-energy pre-estimate.
3. Dimensions:
   - `Capacity`: delivery payload_kg, per-vehicle cap = `payload_kg`.
   - `Time`: travel + `service_min`; upper bound per node = `deadline_min`; vehicle speed from `speed_kmph` by category.
   - `Energy` (Wh): per-vehicle transit `E_arc`, cap = `C_usable × (SoC − reserve)` (+ one top-up `C_usable × (charge_target − reserve)` when `allow_charging_stops`).
4. Each delivery gets `AddDisjunction([node], penalty)`; priority maps normal/high/urgent to 1/2/3 and penalty must be at least 10× the largest plausible route cost in paise, so drops represent infeasibility.
5. `SetFixedCostOfVehicle` to discourage using many vehicles.
6. Search: `PARALLEL_CHEAPEST_INSERTION`, `GUIDED_LOCAL_SEARCH`, time limit = `max_solve_seconds / 2` per mode in compare.

### Post-pass (`postprocess.py`)
1. Rebuild each route and simulate SoC per leg (with exact per-leg load).
2. At the first leg that breaches the reserve, call `advisor.advise(...)` with stations within a bounded detour.
3. Insert the chosen charge/swap stop; recompute downstream SoC, time, lateness.
4. If no feasible option: remove the highest-cost delivery on that route, re-solve (max 2 loops).
5. Compute exact route `W`, ₹, CO₂, and fill `route_stops` and `advisor_decisions`.

### Reason codes for unassigned deliveries
`PAYLOAD_TOO_HEAVY`, `NO_BATTERY_RANGE`, `DEADLINE_MISSED`, `NO_COMPATIBLE_STATION`, `VEHICLE_UNAVAILABLE`, `CONNECTOR_INCOMPATIBLE`, `BELOW_RESERVE`, `STRANDING_RISK_TOO_HIGH` only (from `enums.json`). Determine by checking each vehicle against the delivery in isolation.

### Compare (`compare.py`)
Run Standard then EVision on identical inputs. Return per-vehicle assignment diffs, total deltas (₹, kWh, minutes, wear), and text explanations such as "EV-05 (SoH 78%) received a shorter route because its wear cost per kWh is higher."

---

## 7. Advisor (M1)

```python
advise(vehicle_state, leg_ctx, stations, hour, cfg) -> AdvisorResult
```
Inputs: current SoC/SoH, energy needed to finish the route plus reserve, deadline slack, candidate stations.

Options:
- **continue** — allowed if reserve holds and stranding risk ≤ threshold.
- **charge @ station** — connector compatible, available, reachable with hard floor; `energy_required = target_soc − arrival_soc`; cost = energy ₹ (station tariff or ToD) + wear ₹ + idle time ₹ + late penalty ₹ + detour (km and min).
- **swap @ station** — vehicle `swap_compatible` and network matches; time = `swap_time_min`; cost = swap price × kWh swapped + time ₹ + detour.

Return the full option table (feasible and rejected with reasons) and the winner (min total ₹, tie → lower risk). Every option includes `co2_g`.

### Break-even (`GET /api/advisor/breakeven`)
For `km` in range: `E_day = km × e_v × L`. Overnight depot charging covers the first battery at off-peak tariff with zero idle cost. Energy beyond `C_usable × (SoC_start − reserve)` needs en-route energy: compute cost per km for **charge** (tariff × kWh + idle time) and **swap** (swap price × kWh + swap time). Return arrays for the chart and the first `km` where swap becomes cheaper (or `null`).
Sanity target: for a scooter-class vehicle the crossover should land in the low-hundreds km/day. If it does not, revisit assumptions rather than hard-coding the answer.

---

## 8. Matrix and OSRM (M4)

- `matrix.build(nodes, profile)` → `dist_km`, `time_min`, metadata `{source: osrm|cache|haversine}`.
- OSRM `table` call for all nodes in one request, short timeout (3 s). Cache by rounded-coordinate key into `osrm_cache.json`.
- Fallback: haversine × `circuity_factor` for distance only. Compute travel time from category `speed_kmph` for every distance source.
- Route geometry: OSRM `route` call per final route; on failure return straight segments.
- The public OSRM demo server is for light use only: always cache and keep the fallback.

---

## 9. API contract

All responses are JSON; errors use `{"error": {"code": "...", "message": "..."}}`.

### Fleet
| Method | Path | Notes |
|---|---|---|
| GET | `/api/vehicles` | list |
| POST | `/api/vehicles` | create; validate soc/soh in 0–1 |
| PATCH | `/api/vehicles/{id}` | update soc, soh, availability, etc. |
| DELETE | `/api/vehicles/{id}` | |

### Deliveries
| Method | Path |
|---|---|
| GET/POST | `/api/deliveries` |
| DELETE | `/api/deliveries/{id}` |

### Stations
| Method | Path | Notes |
|---|---|---|
| GET | `/api/stations?lat=&lon=&radius_km=&connector=&type=` | filtered list |
| PATCH | `/api/stations/{id}` | `{"availability_status": "unavailable"}` (Scenario B) |
| POST | `/api/stations/sync` | optional live refresh with cache |

### Optimization
`POST /api/optimize`
```json
{
  "depot": {"latitude": 23.1815, "longitude": 79.9864},
  "delivery_ids": [1, 2, 3, 4, 5],
  "mode": "compare",
  "objective_profile": "balanced",
  "reserve_soc_percent": 15,
  "allow_charging_stops": true,
  "shift_start_hour": 9,
  "max_solve_seconds": 8
}
```
`mode`: `standard` | `evision` | `compare`. `objective_profile`: `balanced` | `min_energy` | `min_wear` | `fastest`. Depot coordinates are illustrative.

Response (numbers are illustrative):
```json
{
  "run_id": 101,
  "status": "success",
  "matrix_source": "osrm",
  "results": {
    "evision": {
      "summary": {"vehicles_used": 3, "deliveries_assigned": 5, "distance_km": 126.4,
                  "energy_kwh": 24.8, "time_min": 410, "wear_rel": 31.2,
                  "cost_inr": 1840, "co2_g": 17360},
      "routes": [{
        "vehicle_id": 2,
        "delivery_ids": [1, 3],
        "distance_km": 42.5, "energy_kwh": 7.2, "time_min": 118,
        "wear_rel": 8.4, "wear_inr": 67, "cost_inr": 412, "co2_g": 5040,
        "suitability_score": 91.4,
        "stops": [{"type": "depot", "eta_min": 0, "soc": 0.82},
                  {"type": "delivery", "ref_id": 1, "eta_min": 24, "soc": 0.71},
                  {"type": "swap", "ref_id": 7, "eta_min": 51, "soc_arrival": 0.19, "soc_departure": 0.95}],
        "advisor": {"chosen": "swap", "options": [
          {"type": "continue", "feasible": false, "reason": "BELOW_RESERVE"},
          {"type": "charge", "station_id": 3, "total_inr": 96, "added_time_min": 38, "co2_g": 910, "stranding_risk": 0.01},
          {"type": "swap", "station_id": 7, "total_inr": 71, "added_time_min": 5, "co2_g": 910, "stranding_risk": 0.01}]},
        "explanation": ["Chosen over EV-05: lower wear cost at this load (SoH 96% vs 78%)"]
      }],
      "unassigned": []
    },
    "standard": {"summary": {}, "routes": [], "unassigned": []}
  },
  "comparison": {"delta_cost_inr": -140, "delta_wear_rel": -6.1, "delta_time_min": 12, "changed_assignments": [2, 5]}
}
```

| Method | Path | Notes |
|---|---|---|
| GET | `/api/optimize/{id}` | stored result |
| GET | `/api/optimize/{id}/compare` | comparison only |
| GET | `/api/routes/{id}` | geometry (GeoJSON LineString per route) |

### What-if
`POST /api/whatif`
```json
{
  "base_run_id": 101,
  "mutations": [
    {"type": "set_vehicle", "vehicle_id": 5, "soc": 0.30},
    {"type": "set_vehicle", "vehicle_id": 5, "soh": 0.70},
    {"type": "station_unavailable", "station_id": 3},
    {"type": "add_delivery", "dest_lat": 23.2, "dest_lon": 79.95, "payload_kg": 80, "priority": 3, "deadline_min": 90},
    {"type": "scale_payload", "factor": 1.3}
  ]
}
```
Re-runs the solver on a mutated copy of the base snapshot (does not change the live DB) and returns the new result plus a diff against the base.

### Advisor, analytics, admin
| Method | Path | Notes |
|---|---|---|
| GET | `/api/advisor/breakeven?vehicle_id=&km_min=40&km_max=200` | arrays `km[]`, `charge_inr_per_km[]`, `swap_inr_per_km[]`, `crossover_km` |
| GET | `/api/analytics/fleet` | counts, avg SoC/SoH, energy by vehicle, charging vs swap share, ₹/delivery, CO₂ |
| POST | `/api/admin/reset` | reset the demo user's data and seeded stations/catalog only |
| GET/PUT | `/api/config` | read/update cost assumptions |
| GET | `/api/health` | |

**Contract freeze at H1.** Changes after that go through M2 and are announced in the team chat.

---

## 10. Demo data (M4)

- `ev_catalog.json`: representative 2W/cargo 2W/4W models with `source_url` or a clear `estimated: true` flag.
- Demo fleet (fictional): EV-01 scooter 4 kWh SoH 96%, EV-02 scooter 3.5 kWh SoH 82%, EV-03 cargo 2W 6 kWh SoH 91%, EV-04 van 35 kWh SoH 96%, EV-05 van 30 kWh SoH 78%. Mark EV-01/EV-02 swap-compatible and give one vehicle a different connector for Scenario C.
- `stations_seed.json`: 20–30 points around the demo city including 4–6 swap points and a few chargers with mixed connectors and tariffs.
- `demo_scenarios.json`: Scenario A–D initial states so `POST /api/admin/reset` restores them.
- **Tune the seed so Scenario A visibly changes assignments between Standard and EVision.** Do this early (by H6).

---

## 11. Testing (M1 + M4)

| Test | Type |
|---|---|
| energy, wear, feasibility formulas with hand-calculated cases | unit |
| advisor chooses expected option in 4 canned situations | unit |
| stranding risk monotonic in margin | unit |
| payload-too-heavy and connector-incompatible deliveries rejected | unit/API |
| Scenario A: assignments differ Standard vs EVision | golden |
| Scenario B: station unavailable → alternative or unassigned with reason | integration |
| `POST /api/admin/reset` then full optimize without manual DB edits | integration |
| OSRM down → fallback still returns a result | integration |

---

## 12. Backend task breakdown

| Hours | M1 (core/optimizer) | M2 (API/DB) | M4 (data/integration) |
|---|---|---|---|
| H0–1 | agree formulas, units | schemas + OpenAPI skeleton | list demo data needs |
| H1–4 | `energy.py`, `battery.py`, solver v0 on haversine | models, CRUD, seed, `/optimize` stub with mock JSON | `stations_seed.json`, `ev_catalog.json`, `osrm.py` + cache |
| H4–6:30 ⭐ | EVision arc cost, compare, `advisor.py` v1 | wire solver to API, persist runs | matrix integration, tune Scenario A seed |
| H6:30–8 | postprocess SoC simulation, reason codes | analytics endpoint, reset endpoint | integration tests |
| H8–11 | break-even, ToD tariff, carbon, `risk.py`, re-solve loop | `/api/whatif`, station PATCH | Scenario B/C data, disruption test |
| H11–13 | tune weights, unit tests | error handling, config API | scenario scripts, golden tests |
| H13–15 | bug fixes only | API docs polish | demo script, backup data |
| H15–16 | freeze | freeze | rehearse and verify reset |

---

## 13. Definition of done (backend)

- `POST /api/admin/reset` then `POST /api/optimize {mode: compare}` returns valid results with no manual steps.
- Every assignment has distance, energy, time, wear, ₹, CO₂ and an explanation.
- Infeasible deliveries come back as unassigned with a reason code.
- Advisor returns the full option table for any route needing energy.
- Optimizer still runs with OSRM and sync services disabled.
