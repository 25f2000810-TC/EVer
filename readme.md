# EVision 2.0 — BatteryLife-Aware EV Fleet Optimization

> **TECHNEX-26 · Problem Statement ID: R2**
> *Sustainable EV Fleet Scheduling and Energy Utilization Management*

EVision is a fleet decision-support platform that jointly decides **which EV does which delivery, on which route, and how/where it gets its energy** (charge, swap, or keep going) while accounting for battery health, battery wear, tariff, time and carbon.

| Doc | What it covers |
|---|---|
| [`readme.md`](readme.md) | Problem, plan, solution (this file) |
| [`architecture.md`](architecture.md) | System design, data flow, components |
| [`backend.md`](backend.md) | Backend stack, DB schema, APIs, algorithms, tasks |
| [`status.md`](status.md) | Phases, milestones, live progress tracker |

---

## 1. The problem (R2)

Logistics fleets are going electric, which makes coordinating **delivery demand, fleet energy, battery capacity and charging resources** much harder. Poor vehicle allocation, inefficient routes and uncoordinated charging:

- increase energy consumption,
- accelerate battery wear,
- put pressure on charging infrastructure.

**The challenge:** build a software platform that uses vehicle records, battery specifications, delivery schedules, route data and charging-station information to recommend

1. vehicle-to-delivery assignments,
2. efficient routes,
3. practical charging schedules,

with a **centralized dashboard** for fleet-wise energy consumption, battery utilization and charging efficiency.

### Why this is hard in practice (especially in India)

- Mixed fleets: scooters, cargo 2W and vans have very different batteries, payloads and connectors.
- Batteries age differently. A low-SoH vehicle does not have the range its nameplate suggests.
- Charging is slow and uncertain; **swapping** (a few minutes) is now a real option for delivery fleets.
- Time spent waiting on a charger is lost revenue. Whether to charge or swap depends on daily distance, tariff and deadlines.
- Most route planners optimise distance and time only.

---

## 2. Our solution

EVision runs one optimization that treats **assignment + routing + energy decisions + battery wear** together, and prices everything in one currency: **₹ per delivery** (plus CO₂).

### Three differentiators

1. **BatteryLife Intelligence** — SoC, SoH, trip energy and depth-of-discharge feed a *relative battery wear cost* used in vehicle assignment.
2. **Joint vehicle–route–energy optimization** — OR-Tools assigns and routes, then an advisor decides how each vehicle gets energy.
3. **Heterogeneous EV compatibility** — payload, battery size, connector type and swap compatibility are hard constraints.

### ⭐ Standout feature: Swap-or-Charge-or-Continue Advisor + ₹/CO₂ ledger

When a vehicle's route needs more energy than it has, the advisor compares three options and explains the winner:

| Option | What it considers |
|---|---|
| **Charge** | detour, charging time, time-of-day tariff, wear |
| **Swap** | swap price, a few minutes of downtime, connector/swap compatibility |
| **Continue** | stranding risk against the reserve and the deadline |

Every option is scored as **true cost per delivery = energy ₹ + wear ₹ + time ₹ + late-penalty ₹** (CO₂ shown alongside). A **break-even slider** (daily km per vehicle) shows the decision flipping from charging to swapping as utilisation rises, mirroring the economics reported for Indian two-wheeler fleets.

> Why this matters: battery-wear-aware dispatch is already studied in research (mostly buses and generic fleets), so we do **not** claim wear-awareness alone is new. Our claim is the **integration** — assignment, routing, charge-vs-swap, wear, tariff and carbon in one explainable decision engine for mixed Indian fleets. We cannot claim no one else offers similar functionality.

---

## 3. How it works

```
Fleet + Deliveries + Stations
        │
        ▼
1. Road matrix (OSRM → cache → haversine fallback)
2. Per-vehicle arc costs in ₹  (energy + time + distance [+ wear in EVision mode])
3. OR-Tools multi-vehicle solve
   (capacity, time/deadline, battery-energy dimension, optional deliveries)
4. Advisor post-pass on each route
   (simulate SoC → continue / charge / swap → stranding risk → ₹ & CO₂)
5. Re-solve if a route becomes infeasible (max 2 loops)
6. Compare Standard vs EVision, explain differences
```

**Standard mode** optimises distance + time + energy. **EVision mode** adds battery wear. Both run on the same input so the dashboard can show what BatteryLife changes.

### Key formulas (details in `backend.md`)

```
Usable capacity   C_usable = C_nominal × SoH
Trip energy       E = D × e_v × L × M          L = 1 + 0.20 × (payload / payload_capacity)
Feasibility       C_usable × SoC − E ≥ C_usable × reserve
Depth of discharge DoD = E / C_usable
Relative wear     W = E × [1 + a(1 − SoH) + b × DoD²]   (relative score, NOT % degradation)
Wear in ₹         wear_₹ = W × (pack ₹/kWh ÷ rated cycles)   (configurable assumption)
Option cost       total_₹ = energy_₹ + wear_₹ + time_₹ + late_penalty_₹
```

---

## 4. Scope for the 16-hour build

### Must have (MVP)
- Fleet and delivery management (CRUD), mixed 2W/4W fleet
- Energy-aware multi-vehicle optimization with payload, battery, time constraints
- BatteryLife wear in the objective, **Standard vs EVision comparison**
- Swap-or-Charge-or-Continue Advisor with seeded stations (chargers + swap points)
- Map with routes, stops and stations; results dashboard
- One-click demo reset

### Should have (after the 6:30 checkpoint)
- Break-even slider (daily km), ToD tariff, carbon ledger
- Stranding-risk score
- Station disruption (click a station to mark it unavailable, re-optimize)
- What-if drawer (change SoC/SoH, add urgent delivery, change payload)

### Cut from the original 24-hour plan
| Cut | Replacement |
|---|---|
| RAG / ChromaDB assistant | Curated `ev_catalog.json` |
| Custom A* / Dijkstra loops | OSRM matrix + cache + haversine fallback |
| Live Overpass / Open Charge Map dependence | Curated `stations_seed.json` (optional sync if time) |
| `ev_specifications` DB table | JSON catalog loaded at seed time |
| 7 frontend pages | 4 pages + what-if drawer |
| Pickup–delivery pairs | Depot-based last-mile drops (single stop per delivery) |
| Multiple en-route energy stops | Up to 1 per vehicle in v1 (2 is a stretch) |
| PostgreSQL/PostGIS | SQLite (migration path documented) |

---

## 5. Tech stack

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript + Vite, Tailwind CSS, Leaflet + OpenStreetMap, Recharts |
| Backend | Python 3.11, FastAPI, Pydantic v2, Uvicorn |
| Database | SQLite + SQLAlchemy |
| Optimization | Google OR-Tools (RoutingModel), NumPy |
| Routing | OSRM (with local cache and haversine fallback) |
| Data | Curated JSON (vehicles, stations, tariffs, carbon profile); optional Overpass / Open Charge Map sync |
| Tooling | Git + GitHub, pytest, FastAPI Swagger (`/docs`) |

---

## 6. Demo scenarios

| ID | Name | Shows |
|---|---|---|
| **A** | Standard vs BatteryLife | Same deliveries, different assignments once wear is priced; "why" explanations |
| **B** | Charging station disruption | Click a station → unavailable → re-optimize → alternative station, extra km/min, or unassigned with reason |
| **C** | Mixed fleet | Scooters vs vans, payload-based selection, connector incompatibility, a swap-compatible vehicle |
| **D** | Break-even | Slide daily km up; advisor flips charge → swap; ₹/km and CO₂ ledger updates |

Demo fleet (fictional, not manufacturer-verified): EV-01 scooter 4 kWh/96% SoH, EV-02 scooter 3.5 kWh/82%, EV-03 cargo 2W 6 kWh/91%, EV-04 van 35 kWh/96%, EV-05 van 30 kWh/78%.

---

## 7. 16-hour timeline (H = elapsed hours)

| Phase | Hours | Focus |
|---|---|---|
| P0 | H0–1 | Foundation, API contract, seed design |
| P1 | H1–4 | Parallel modules (optimizer v0, DB/CRUD, UI shell, data) |
| **P2 ⭐** | **H4–6:30** | **Three priority features live (checkpoint)** |
| P3 | H6:30–8 | Stabilise, comparison view, full-workflow gate |
| P4 | H8–11 | Advisor depth: break-even, tariff, carbon, risk, disruption |
| P5 | H11–13 | What-if, scenarios A–D, tests |
| P6 | H13–15 | Polish, analytics, docs, backup demo |
| P7 | H15–16 | **Freeze**, rehearse, submit |

Live tracking is in [`status.md`](status.md).

### The 3 features that must be ready by 6:30
1. **End-to-end optimizer** — seeded fleet and deliveries → OR-Tools → routes on the map with distance/energy/time KPIs.
2. **BatteryLife comparison** — wear-aware assignment, Standard vs EVision side by side with "why this vehicle".
3. **Advisor v1** — continue/charge/swap options with ₹, minutes and risk for routes that need energy, shown as a decision card.

---

## 8. Team

| Member | Role | Owns |
|---|---|---|
| M1 | Python / optimization lead | `core/` formulas, OR-Tools solver, advisor |
| M2 | Backend | FastAPI, SQLAlchemy, CRUD, optimizer integration, reset/seed |
| M3 | Frontend | React app, map, results, advisor UI, what-if drawer |
| M4 | Data / integration / demo | Stations, EV catalog, OSRM cache, scenarios, tests, docs, demo script |

Rules: API contract frozen by **H1**; mock JSON first on both sides; separate files per member; integration time is protected.

---

## 9. How this maps to the evaluation criteria

| Criterion | Our answer |
|---|---|
| Problem understanding | Mixed fleets, battery health, charge-vs-swap, deadlines, India's delivery context |
| Innovation & originality | Integrated advisor + wear + ₹/CO₂ ledger; break-even decision flip |
| Technical feasibility | OR-Tools + OSRM + transparent formulas, tested scenarios, fallbacks everywhere |
| Practical impact & scalability | ₹/delivery and CO₂ reporting, swap economics, clear migration path |
| Presentation & clarity | 4 clean pages, one signature screen, scripted demo A–D, **PS ID R2 shown everywhere** |

> Put **PS ID: R2** in the app header, this README, the PPT and the submission form.

---

## 10. Assumptions and limitations (be upfront with judges)

- Wear cost `W` is a **relative optimization score**, not measured capacity loss. The ₹ conversion uses configurable placeholder assumptions (pack cost, rated cycles).
- Demo vehicle specs are fictional. Tariffs, swap prices, idle cost and grid carbon intensity are **placeholders** in `cost_config.json` and must be replaced with verified figures before any real use.
- Energy model is simplified (no elevation/traffic model, `M = 1`); it does not replace BMS data.
- Charging availability is not live; stations are curated/cached, and unknown availability is treated conservatively.
- v1 supports depot-based drops and at most one en-route energy stop per vehicle.

---

## 11. Future scope

BMS/telemetry integration, wear model calibrated on real battery-aging data, live swap-network and charger APIs, pickup–delivery pairs, multi-depot, rolling re-optimization, grid-carbon forecasts, PostgreSQL/PostGIS, multi-tenant fleet accounts.

---

## 12. Quick start

```bash
# backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000    # docs at http://localhost:8000/docs

# frontend
cd frontend
npm install
npm run dev                                  # http://localhost:5173
```

Reset demo data: `POST /api/admin/reset` (or the **Reset demo** button in the UI).

### Repository layout
```
evision/
├── readme.md  architecture.md  backend.md  status.md
├── backend/   (see backend.md)
└── frontend/  (see architecture.md §8)
```

---

## 13. References used in our research

- Battery-degradation-aware fleet routing and dispatch (academic): arXiv 2203.04642; degradation-aware e-bus dispatch (TRB/Elsevier 2026); Sydney e-bus scheduling with degradation (WEVJ 17(4), 174).
- Swap vs point-charging economics for Indian two-wheelers: ICCT working paper as summarised in the SBI CoE Chakra e-mobility newsletter.
- Delivery-fleet swapping in India: Instamart × Yuma Energy announcement (Sept 2026).
- Carbon- and price-aware charging signals: Electricity Maps (e-mobility solutions).
