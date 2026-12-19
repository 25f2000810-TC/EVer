# Contract changelog

## 2026-12-19
- Added protected `GET /api/scenarios` presets A–D.
- Added optional vehicle ranking detail fields and break-even `crossover_reason`.
- Documented OSRM/cache/estimated distance and geometry provenance; existing response fields and error envelope remain unchanged.
- Added protected depot charging schedule POST/GET operations, persistent per-user schedule snapshots, reset cleanup for demo schedules, and the Scenario E overnight flow.
- Expanded fleet analytics with route and schedule provenance, battery-use estimates, charging efficiency definitions and infrastructure metrics while retaining legacy dashboard keys.
- Added charging schedule/site-power placeholder settings and advertised the charging schedule capability in health.
