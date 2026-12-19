# EVision 2.0 — Project Status

> **TECHNEX-26 · PS ID: R2** · 16-hour build · Update this file after **every milestone**.

| | |
|---|---|
| **Hackathon start time** | ____ (fill in) |
| **6:30 checkpoint** | H+6:30 from start (edit here if it is a wall-clock time) |
| **Current phase** | P0 — Foundation |
| **Last updated** | — |
| **Overall progress** | 0 / 8 phases complete |

**Legend:** ⬜ Not started · 🟡 In progress · ✅ Done · ❌ Blocked · ✂️ Cut

---

## 1. Phase overview

| # | Phase | Hours | Milestone | Status |
|---|---|---|---|---|
| P0 | Foundation | H0–1 | M0 Skeleton + contract frozen | ⬜ |
| P1 | Parallel modules | H1–4 | M1 Modules ready | ⬜ |
| **P2 ⭐** | **Three priority features** | **H4–6:30** | **M2 Priority-3 live (checkpoint)** | ⬜ |
| P3 | Stabilise + comparison + workflow gate | H6:30–8 | M3 Scenario A runs from reset | ⬜ |
| P4 | Advisor depth | H8–11 | M4 Break-even, tariff, carbon, risk, disruption | ⬜ |
| P5 | What-if, scenarios, tests | H11–13 | M5 Scenarios A–D pass | ⬜ |
| P6 | Polish, analytics, docs | H13–15 | M6 Presentation-ready | ⬜ |
| P7 | Freeze and rehearse | H15–16 | M7 Submitted | ⬜ |

---

## 2. ⭐ 6:30 gate — the 3 features that must be ready

| # | Feature | Done when | Owner | Status |
|---|---|---|---|---|
| F1 | **End-to-end optimizer** | After reset, one click on Optimize returns routes for ≥2 vehicles; map shows routes; KPIs (distance, energy, time) visible; overweight delivery is rejected | M1 + M2 + M3 | ⬜ |
| F2 | **BatteryLife comparison** | Compare mode shows Standard vs EVision side by side; wear score and "why this vehicle" text present; Scenario A assignments visibly differ | M1 + M3 | ⬜ |
| F3 | **Advisor v1** | For a route needing energy, response lists continue / charge / swap options with ₹, minutes and risk; chosen option highlighted in a decision card; connector-incompatible stations filtered out | M1 + M4 + M3 | ⬜ |

If any F1–F3 is at risk at H5, cut everything outside them (what-if, carbon, analytics polish) until they pass.

---

## 3. Phase details

### P0 — Foundation (H0–1)  ⬜
- [ ] Repo, folder structure, `.gitignore`, branches/ownership agreed
- [ ] Python and Node environments working on all laptops
- [ ] API contract frozen (`backend.md` §9) and shared
- [ ] DB schema agreed
- [ ] Demo dataset outline (fleet, deliveries, stations) agreed
- [ ] PS ID **R2** added to README and app header

### P1 — Parallel modules (H1–4)  ⬜
- [ ] M1: `energy.py`, `battery.py` with unit tests
- [ ] M1: solver v0 (capacity + time) on haversine matrix
- [ ] M2: models, CRUD endpoints, seed script, `/optimize` stub returning mock JSON
- [ ] M3: Vite + Tailwind shell, navigation, Fleet/Deliveries pages, Leaflet map reading mock JSON
- [ ] M4: `stations_seed.json` (20–30 incl. swap), `ev_catalog.json`, `osrm.py` with cache and fallback
- [ ] Milestone M1 review: each module runs standalone

### P2 ⭐ — Priority features (H4–6:30)  ⬜
- [ ] F1 end-to-end optimizer (solver ↔ API ↔ UI ↔ map)
- [ ] F2 EVision wear cost in arc costs + compare mode + explanations
- [ ] F3 `advisor.py` v1 + station data wired + decision card in UI
- [ ] Scenario A seed tuned so Standard and EVision differ
- [ ] Milestone M2 demo to the team (record a short screen capture as backup)

### P3 — Stabilise and gate (H6:30–8)  ⬜
- [ ] SoC simulation along routes, exact per-route wear
- [ ] Reason codes for unassigned deliveries
- [ ] Comparison table (₹, kWh, min, wear, vehicles used)
- [ ] `POST /api/admin/reset` and UI reset button
- [ ] **Gate:** full workflow (reset → optimize → compare → map) works with no manual DB edits

### P4 — Advisor depth (H8–11)  ⬜
- [ ] Break-even endpoint and slider chart (charge vs swap flip)
- [ ] Time-of-day tariff and carbon ledger (₹ and CO₂ per delivery)
- [ ] Stranding-risk score
- [ ] Station disruption: click station → unavailable → re-optimize (Scenario B)
- [ ] Swap compatibility and connector mismatch (Scenario C)
- [ ] Re-solve loop (max 2) when a route becomes infeasible

### P5 — What-if, scenarios, tests (H11–13)  ⬜
- [ ] What-if drawer and `POST /api/whatif` with diff view
- [ ] Scenarios A, B, C, D scripted and passing
- [ ] Unit tests for formulas and advisor; golden test for Scenario A
- [ ] OSRM-down fallback test

### P6 — Polish, analytics, docs (H13–15)  ⬜
- [ ] Dashboard analytics (SoC/SoH distribution, energy by vehicle, charging vs swap share)
- [ ] UI polish, empty/loading/error states, "estimated distances" badge
- [ ] Architecture diagram exported, README final
- [ ] Demo script and PPT (PS ID R2 on every relevant slide)
- [ ] Backup demo video and screenshots

### P7 — Freeze and rehearse (H15–16)  ⬜
- [ ] **Feature freeze at H15**
- [ ] Fix critical bugs only
- [ ] Full workflow test from a clean clone
- [ ] Two timed rehearsals
- [ ] Final submission with PS ID R2 clearly mentioned

---

## 4. Acceptance checklist (final)

**Fleet and deliveries**
- [ ] Add 2W and 4W vehicles; add multiple deliveries with different payloads
- [ ] Overweight assignment rejected; availability and deadlines respected

**Optimization**
- [ ] Multi-vehicle assignments; road distances (OSRM/cache) with visible source badge
- [ ] Trip energy estimated; reserve respected
- [ ] Standard vs EVision comparison with explanations

**BatteryLife and Advisor**
- [ ] SoC and SoH used; relative wear shown (never labelled as % degradation)
- [ ] Continue / charge / swap options with ₹, minutes, CO₂, risk
- [ ] Break-even slider flips the recommendation
- [ ] Station disruption re-optimizes; unknown availability handled safely

**Application**
- [ ] Routes and stations on map; fleet analytics visible
- [ ] What-if runs and shows differences
- [ ] Results stored; demo runs from reset with no manual DB edits
- [ ] PS ID R2 visible in app, README, PPT and submission

---

## 5. Risks and mitigations

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Scenario A shows no difference between Standard and EVision | Weak demo | Tune seed data and wear coefficients by H6; keep a pre-tuned scenario file | M1 + M4 |
| OSRM slow/unreachable | Broken demo | Cache + haversine fallback, badge in UI | M4 |
| OR-Tools model too slow or infeasible | No results | Optional deliveries with penalties, small instance size, 8 s cap | M1 |
| Beginner teammates blocked | Delays | Mock JSON, small tickets, M1 reviews PRs, pair on the first integration | all |
| Scope creep | Missed gate | Cut order: carbon → analytics polish → what-if → stranding risk | lead |

**Cut order if behind schedule:** carbon ledger → stranding risk → analytics polish → what-if drawer → break-even chart. Never cut F1–F3.

---

## 6. Update log

Add one row per milestone.

| Date/time | Milestone | Status change | Notes / blockers | Updated by |
|---|---|---|---|---|
| | M0 | | | |
| | M1 | | | |
| | M2 ⭐ | | | |
| | M3 | | | |
| | M4 | | | |
| | M5 | | | |
| | M6 | | | |
| | M7 | | | |
