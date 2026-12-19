# EVision 2.0 — Architecture

> **TECHNEX-26 · PS ID: R2** — Sustainable EV Fleet Scheduling and Energy Utilization Management

---

## 1. Design principles

1. **The optimizer must always work.** OSRM, station sync and every optional service have a fallback; the core solve needs only the local DB and cached data.
2. **Transparent math over black boxes.** Every number on screen traces to a documented formula and a configurable assumption.
3. **One currency.** The solver objective and the advisor ledger are both in ₹, so "why" explanations are consistent.
4. **Verified numbers only.** Optimizer inputs are structured values from the DB/JSON, never generated text.
5. **Parallel build.** Contracts first, mock JSON on both sides, separate files per member.

---

## 2. System overview

```mermaid
flowchart TD
    UI["Frontend: React + TypeScript + Vite + Tailwind<br/>Leaflet map, Recharts"]
    API["FastAPI backend<br/>REST, validation, orchestration"]
    CORE["core/ : energy, battery wear, suitability,<br/>carbon, stranding risk, advisor"]
    OPT["optimizer/ : matrix builder, OR-Tools solver,<br/>post-pass, compare"]
    SVC["services/ : OSRM client, stations sync, seed"]
    DB[("SQLite + SQLAlchemy")]
    DATA[/"data/*.json<br/>ev_catalog, stations_seed, cost_config,<br/>osrm_cache, demo_scenarios"/]
    OSRM["OSRM routing server"]
    EXT["External ingestion deferred<br/>seed JSON only"]

    UI -->|"REST / JSON"| API
    API --> CORE
    API --> OPT
    API --> SVC
    API --> DB
    OPT --> CORE
    OPT --> SVC
    SVC --> OSRM
    SVC --> DATA
    DB --- DATA
```

Text fallback:

```
React UI ──REST──> FastAPI ──> optimizer/ ──> core/ (formulas, advisor)
                      │            │
                      │            └──> services/osrm ──> OSRM → cache → haversine
                      ├──> SQLite (fleet, deliveries, stations, runs)
                      └──> data/*.json (catalog, tariffs, carbon, cache)
```

---

## 3. Components

| Component | Responsibility | Owner |
|---|---|---|
| `frontend/` | Dashboard, fleet/deliveries, optimize + map, BatteryLife & Advisor screen, what-if drawer | M3 |
| `api/` | Routes, request validation, run persistence, error mapping | M2 |
| `core/energy.py` | Trip energy, payload factor, usable capacity, feasibility | M1 |
| `core/battery.py` | DoD, relative wear `W`, ₹ conversion | M1 |
| `core/suitability.py` | Suitability score `S` (explanations and tie-break, not the solver objective) | M1 |
| `core/advisor.py` | Continue / charge / swap options, cost scoring, selection | M1 |
| `core/risk.py` | Stranding probability (Monte Carlo on consumption) | M1 |
| `core/carbon.py` | gCO₂ per kWh by hour, ledger | M4 |
| `optimizer/matrix.py` | Distance/time matrix with cache and fallback | M4 + M1 |
| `optimizer/solver.py` | OR-Tools model, dimensions, per-vehicle arc cost, disjunctions | M1 |
| `optimizer/postprocess.py` | SoC simulation, advisor insertion, re-solve loop, reason codes | M1 |
| `optimizer/compare.py` | Standard vs EVision diff and explanations | M1 |
| `services/osrm.py` | Table + route geometry calls, timeouts, caching | M4 |
| `services/seed.py` | Reset and load demo scenario | M2 + M4 |

---

## 4. Optimize request flow

```mermaid
sequenceDiagram
    participant U as UI
    participant A as FastAPI
    participant M as matrix.py
    participant S as solver.py
    participant P as postprocess.py
    participant D as SQLite

    U->>A: POST /api/optimize (mode=compare)
    A->>D: load vehicles, deliveries, stations, config
    A->>M: build matrices (OSRM, cache, haversine)
    A->>S: solve STANDARD
    A->>S: solve EVISION (wear in arc cost)
    S-->>A: routes per mode
    A->>P: SoC simulation + advisor + re-solve if infeasible
    P-->>A: stops, decisions, ₹, CO2, risk, reasons
    A->>D: persist run + input snapshot
    A-->>U: run_id, both results, comparison, explanations
    U->>A: GET /api/routes/{id} (geometry)
```

---

## 5. Optimizer design

### Stage 1 — Assignment and routing (OR-Tools)

- **Nodes:** depot + one node per delivery (depot-based last-mile; v1 has no pickup–delivery pairs).
- **Vehicles:** only `availability = true`; fixed cost per used vehicle to prefer fewer vehicles.
- **Arc cost per vehicle (₹, scaled to integers):**
  - Standard: `c_dist·km + c_time·min + tariff·kWh`
  - EVision: Standard `+ wear_₹`, where wear uses an arc-level linearization `E_arc × [1 + a(1−SoH) + b·δ²]`. For each vehicle, estimate route energy before solving and set `δ = clamp(estimated_route_energy / C_usable, 0.1, 0.9)`; do not use a fixed DoD. Exact route-level `W` is reported in post-processing.
- **Dimensions:**
  - *Capacity* (kg) — payload.
  - *Time* (min) — travel + service time, delivery deadlines as upper bounds.
  - *Energy* (Wh, per-vehicle transit and capacity) — cap = `C_usable × (SoC − reserve)`, plus one allowed top-up when `allow_charging_stops = true`.
- **Disjunctions:** every delivery is optional with a penalty scaled by priority (normal/high/urgent → 1/2/3). The penalty is at least 10× the largest plausible route cost in paise, so a feasible delivery is not dropped to save cost. Infeasible deliveries become *unassigned with reasons*.
- **Search:** `PARALLEL_CHEAPEST_INSERTION` first solution, `GUIDED_LOCAL_SEARCH`, time limit from request.

### Stage 2 — Energy advisor on each route

Simulate SoC leg by leg. Where a leg would breach the reserve, call the advisor with nearby compatible stations, time of day and deadlines. Insert the chosen stop. If no option is feasible, drop the most expensive delivery on that route and re-solve (max 2 loops).

### Approximations to state to judges
- Leg load factor uses the parcel being delivered (not full remaining load).
- Wear in the solver is linearized; reported wear is exact per route.
- At most one en-route energy stop per vehicle in v1.

---

## 6. Advisor architecture

```
advise(vehicle_state, leg_context, stations, hour, config)
  ├─ candidates: continue | each compatible reachable charger | each compatible swap point
  ├─ per option compute:
  │     detour_km, added_time_min, energy_kwh, energy_₹, wear_₹,
  │     time_₹ (idle cost), late_penalty_₹, co2_g, stranding_risk
  ├─ filter: reachable, connector/swap compatible, available, risk ≤ threshold
  └─ choose min total_₹  (tie → lower risk) and return the full option table for the UI
```

Break-even endpoint: for daily km in a range, energy beyond one battery needs en-route energy. Overnight depot charging covers the first battery at no idle cost; beyond that, charging idles the vehicle while swapping does not, so the cost curves cross as utilisation rises.

---

## 7. Data architecture

| Data | Source | Fallback | Freshness field |
|---|---|---|---|
| Road distance/geometry | OSRM | `osrm_cache.json` → haversine × circuity factor | `source` in matrix metadata; time is always computed from category `speed_kmph` |
| Charging/swap stations | Curated `stations_seed.json` | no external ingestion in Phase 1 | `source`, `last_verified_at` |
| Vehicle specs | Curated `ev_catalog.json` | manual values flagged as estimated | `source_url`, `retrieved_at` |
| Tariff, swap price, idle cost, carbon | `cost_config.json` | defaults flagged as placeholders | `config_version` |
| Optimization inputs | DB snapshot per run | none | `input_snapshot` JSON for reproducibility |

Station availability is `available | unavailable | unknown`; unknown is treated as unavailable for planning and flagged in the UI.

---

## 8. Frontend architecture

```
frontend/src/
├── api/            typed client + mock JSON (used until backend is ready)
├── pages/
│   ├── Dashboard.tsx          fleet KPIs, SoC/SoH distribution, energy, charging efficiency
│   ├── FleetDeliveries.tsx    vehicle and delivery CRUD
│   ├── OptimizeMap.tsx        run, Leaflet map, results, Standard vs EVision
│   └── BatteryAdvisor.tsx     ⭐ signature screen: wear, options table, break-even, ₹/CO2 ledger
├── components/     VehicleCard, RouteLayer, StationMarker, KpiTile, DecisionCard,
│                   CompareTable, WhatIfDrawer, BreakEvenChart
├── state/          run results, selected vehicle (React state or Context)
└── types/          shared TS types mirroring backend schemas
```

**Map layers:** depot, delivery markers (by priority), route polylines (by vehicle), station markers (charger vs swap, grey when unavailable). **Clicking a station toggles availability** — this drives Scenario B.

**Pages:** 4 pages plus a what-if drawer opened from the optimize screen. The header shows **PS ID: R2**.

---

## 9. API surface (summary)

| Group | Endpoints |
|---|---|
| Fleet | `GET/POST /api/vehicles`, `PATCH/DELETE /api/vehicles/{id}` |
| Deliveries | `GET/POST /api/deliveries`, `DELETE /api/deliveries/{id}` |
| Stations | `GET /api/stations`, `PATCH /api/stations/{id}`, `POST /api/stations/sync` (optional) |
| Optimization | `POST /api/optimize`, `GET /api/optimize/{id}`, `GET /api/optimize/{id}/compare`, `GET /api/routes/{id}` |
| Advisor | `GET /api/advisor/breakeven` |
| What-if | `POST /api/whatif` |
| Analytics | `GET /api/analytics/fleet` |
| Admin | `POST /api/admin/reset`, `GET/PUT /api/config`, `GET /api/health` |

Full request/response contracts are in [`backend.md`](backend.md).

---

## 10. Deployment (hackathon)

- Local: backend on `:8000`, frontend on `:5173` with CORS enabled.
- Demo laptop runs everything offline using cached data; OSRM is a bonus, not a dependency.
- Backup: pre-recorded demo video and exported screenshots of scenarios A–D.

---

## 11. Reliability matrix

| Failure | Behaviour |
|---|---|
| OSRM unreachable or slow | Use cache, then haversine; UI shows a "estimated distances" badge |
| Overpass / OCM unavailable | Use `stations_seed.json` |
| Solver finds no feasible route for a delivery | Delivery returned as unassigned with a reason code |
| Station availability unknown | Treated as unavailable; flagged |
| Geometry fetch fails | Draw straight polylines between stops |
| Frontend ahead of backend | Frontend reads `api/mock` JSON |

---

## 12. Security and privacy (kept minimal)

Bearer-token auth is required except for `GET /api/health`, `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/catalog/vehicles`, `GET /api/stations` (including station detail reads), and `GET /api/geocode`. Passwords are hashed. Secrets stay in `.env`, never committed; CORS is limited to the dev origin.

---

## 13. Scalability path

SQLite → PostgreSQL/PostGIS; synchronous solve → background worker with progress polling; cached OSRM → self-hosted OSRM; static carbon table → live grid-carbon API; manual SoC/SoH → BMS/telemetry ingestion; heuristic wear → calibrated model; multi-depot and pickup–delivery; multi-tenant fleets.

---

## 14. Key decisions

| Decision | Why |
|---|---|
| ₹ as the common objective unit | Makes solver, ledger and explanations consistent and judge-friendly |
| Advisor as a post-pass, not inside the solver | Avoids a full EVRP-with-charging solver in 16 hours |
| Suitability score kept for explanation only | Cheap UI value without complicating the objective |
| Depot-based drops only | Removes pickup–delivery complexity |
| Curated data first, live sync optional | Reliability for the demo |
| Drop RAG | Does not affect optimizer correctness or judging criteria enough to justify the time |
