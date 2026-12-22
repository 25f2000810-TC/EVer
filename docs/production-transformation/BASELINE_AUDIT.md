# EVer — Baseline Audit (initial repository pass)

**Branch:** `production-transformation`  
**Audit type:** Static inspection of selected documentation, frontend entry points and backend modules. This is not a complete security review, test run or deployment validation.

## Confirmed repository baseline

- Frontend package: React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router 7, Leaflet/React-Leaflet, Recharts and Lucide.
- Backend dependencies: FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, PostgreSQL driver, PyJWT, bcrypt, NumPy and OR-Tools.
- FastAPI startup runs schema upgrade, non-production seeding, regional import and pending-ingestion resume.
- Existing authenticated product routes include overview, route planner, fleet optimizer, battery advisor, charging planner and ecosystem.
- Existing backend planning and charging services contain operational calculations and constraints; preserve them behind regression tests during UI and architecture work.
- The current global stylesheet already applies a custom dark green/gold instrument-panel theme. The transformation should evolve this into a more neutral graphite/emerald/cyan hybrid system rather than layering another unrelated theme.
- The current database model has user-owned vehicles and deliveries. Profiles contain organization name/role fields, but this is not yet a full organization-membership/role model.
- Login failure throttling is held in process-local memory in the inspected security module; this is not a shared limiter for multi-worker deployments.
- Current station and vehicle catalog data include provenance/trust concepts; future ML must preserve source, freshness and evidence semantics.

## Risks to validate in the full audit

1. **Tenant boundary:** enumerate every query and mutation, especially station, optimization, configuration and admin paths; verify ownership and organization isolation end-to-end.
2. **Authentication lifecycle:** inspect token expiry, logout behavior, revocation, refresh strategy, browser token storage, password policy and rate limiting.
3. **Model and migration safety:** review all Alembic revisions, startup migration behavior, PostgreSQL compatibility, indexes, constraints and rollback procedures.
4. **Energy and battery math:** map each formula to units, assumptions, validation data and tests. Distinguish physics estimates from measured telemetry and learned predictions.
5. **Charging model:** validate taper, efficiency, thermal/power limits, station/site limits, queueing and time-of-use assumptions.
6. **Optimizer correctness:** independently validate every returned route, deadline, capacity, reserve, compatibility and station constraint. Verify solver status before reporting optimality.
7. **Station trust:** verify that directory listing, physical verification, public access, connector operation and current availability are separate states with timestamps and evidence.
8. **ML readiness:** determine whether historical trips, BMS telemetry, charging sessions, station outcomes and trusted labels exist. Do not train or claim accuracy until their quality and permissions are established.
9. **Frontend quality:** inventory all routes, layouts, reusable components, loading/error/empty states, responsive behavior, accessibility and current typecheck/build status.
10. **Production operations:** inspect deployment configuration, secrets, CORS, logs, health checks, backup/restore, CI, dependency scanning and load/security test coverage.

## Required next audit artifacts

- `ARCHITECTURE_AUDIT.md`: module map, dependency boundaries and target-state delta.
- `SECURITY_AUDIT.md`: endpoint authorization matrix, tenant risks and remediation plan.
- `MATHEMATICAL_AUDIT.md`: formulas, units, assumptions and validation status.
- `ML_DATA_READINESS.md`: available data, label quality, leakage risks and first model gate.
- `UI_INVENTORY.md`: route/component map and design-system migration plan.
- `RISK_REGISTER.md`: prioritized P0–P3 issues with owner, impact and acceptance criteria.

## Audit discipline

No test suite, typecheck, build, penetration test, model training or production deployment was executed as part of this initial static pass. Do not interpret this document as a pass/fail certification. Update each finding with file/line evidence and reproducible test results during the full audit.
