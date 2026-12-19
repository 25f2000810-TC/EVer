# Contract changelog

## 2026-12-19
- Defined fleet comparison deltas as EVER minus STANDARD and made comparison explanations report cost, wear, and time changes in their true direction.
- Implemented separate Standard and wear-aware EVer vehicle selection for single-route compare, with deltas derived from each selected route's ledger and per-vehicle ranking values.
- Repositioned the documented available demo swap point on Scenario C's corridor so the OSRM-backed scooter route can reach it and complete with a feasible swap.
- Tuned demo placeholder time, pack, and tariff assumptions and the EV-04/seeded fast-charger setup so the reset compare has lower EVer cost and wear while retaining a real energy stop.
- Extended OSRM prewarming to request and persist geometry for seeded fleet and scenario route stop sequences.
- Added protected `GET /api/scenarios` presets A–D.
- Added optional vehicle ranking detail fields and break-even `crossover_reason`.
- Documented OSRM/cache/estimated distance and geometry provenance; existing response fields and error envelope remain unchanged.
- Added protected depot charging schedule POST/GET operations, persistent per-user schedule snapshots, reset cleanup for demo schedules, and the Scenario E overnight flow.
- Expanded fleet analytics with route and schedule provenance, battery-use estimates, charging efficiency definitions and infrastructure metrics while retaining legacy dashboard keys.
- Added charging schedule/site-power placeholder settings and advertised the charging schedule capability in health.
# Regional data pipeline (additive)
- Added `three_wheeler` to `vehicle_category`. Frontends must display unknown/new category values generically and must not assume only two and four wheelers exist.
- Added regional manufacturer, dealer, government-source and coverage reads; extended catalog and station filters; added nullable station details and vehicle segments.
- Regional files ship empty by design. Populate only from attributed sources or reviewed human CSV entries.

