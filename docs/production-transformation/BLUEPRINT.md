# EVer — Production Transformation Blueprint

**Direction:** Hybrid Future-Tech (premium enterprise usability with restrained futuristic detail)  
**Scope:** Full platform transformation  
**Branch:** `production-transformation`

## Product north star

EVer becomes an AI-assisted electric fleet operations platform. It combines operational data, predictive models and constrained optimization to recommend decisions that are explainable, measurable and safe to execute.

**Decision pipeline:** ingest and validate data → estimate/predict → optimize → independently validate constraints → explain recommendation → capture outcome and feedback.

Machine learning must never silently replace hard operational constraints. OR-Tools remains the deterministic feasibility and allocation engine. ML supplies forecasts, calibrated uncertainty and anomaly signals. Every recommendation exposes data freshness, model version, confidence or interval, and fallback behavior.

## Experience principles

- Premium enterprise usability first; futuristic visual details second.
- Graphite/ink surfaces, restrained emerald and cyan accents, legible neutral text and clear status colors.
- Consistent spacing, typography, tables, charts and responsive layouts.
- Map and fleet context are first-class, but maps never replace accessible tables.
- Purposeful motion; respect reduced-motion settings.
- Never present seeded, estimated, stale or simulated data as live telemetry.

## Target navigation

1. **Command Center** — operational overview, exceptions and decision queue.
2. **Live Fleet** — vehicle status, last-seen timestamps, SoC/SoH and telemetry timeline.
3. **Dispatch & Optimizer** — assignments, route alternatives, constraints and explanations.
4. **Energy Hub** — depot charging, site limits, tariffs and demand forecast.
5. **Battery Intelligence** — measured/estimated health, trends and maintenance signals.
6. **Infrastructure Radar** — station evidence, trust, outages and freshness.
7. **Digital Twin** — reproducible fleet/depot/outage/demand scenarios.
8. **Insights & Reports** — historical cost, carbon and model monitoring.
9. **Administration** — organizations, roles, integrations, policies and audit history.

Retain the existing Route Planner, Fleet Optimizer, Charging Planner, Battery Advisor, ecosystem and Station Trust workflows; reorganize rather than discard them.

## Target architecture

Keep a modular monolith initially. Do not introduce microservices until measured scale or team ownership justifies them.

- **Frontend:** React + TypeScript, shared design system, typed API client, route-level lazy loading, accessible visualizations.
- **API:** FastAPI routers, Pydantic contracts, service layer, explicit versioning and consistent errors.
- **Domain modules:** fleet, dispatch, routing, energy, battery, charging, infrastructure trust, scenarios, analytics, identity and organizations.
- **Optimization:** OR-Tools, hard constraints, objective profiles, independent result validator and reproducible input snapshots.
- **ML platform:** feature definitions, training/evaluation scripts, model metadata/registry, versioned artifacts, inference, drift/quality monitoring and rollback.
- **Persistence:** PostgreSQL production target, Alembic migrations, tenant-scoped records and audit events; retain SQLite for local/demo tests where practical.
- **Async work:** background-job abstraction for ingestion, forecasts, training and long simulations; add Redis/worker when operationally required.
- **Observability:** structured logs, correlation IDs, metrics, traces, health/readiness checks and alerts.
- **Integrations:** telematics/BMS, charging operators, maps, tariffs and carbon sources behind adapters with provenance and failure isolation.

## ML roadmap

### M0 — Data readiness (mandatory)

Inventory trips, routes, vehicle specs, payload, speed, elevation, weather, charging sessions, battery telemetry, station events and outcomes. Define units, timestamps, missingness, source, tenant, consent/retention and quality rules. Split by vehicle and time to prevent leakage. Synthetic data may test pipelines only; it is not evidence of model accuracy.

### M1 — Trip energy prediction (first candidate)

Predict trip energy (kWh) and a prediction interval using distance, elevation, payload, vehicle class/specification, speed/traffic and weather/auxiliary-load context where available. Compare a transparent baseline and the existing physics estimate against gradient-boosted trees such as LightGBM/XGBoost. Evaluate MAE/RMSE, interval coverage and error by vehicle segment. Fall back to the physics estimate for missing or out-of-distribution inputs.

### M2 — Charging demand forecast

Forecast depot/site load and required charging energy by time bucket. Compare seasonal-naive and tree/time-series baselines. Evaluate MAE/WAPE and peak-demand error. Forecasts inform the charging optimizer but never override charger, site-power, deadline or SoC constraints.

### M3 — Station reliability intelligence

Estimate operational/access success only when timestamped operator or verified outcome labels exist. Community reports are evidence, not ground truth. Calibrate probabilities and distinguish directory presence, physical verification, access, connector operation and current availability. Unknown/stale stations remain explicitly unknown and follow a safe planning policy.

### M4 — Battery health and maintenance

Do not claim remaining useful life from SoH snapshots alone. First establish longitudinal BMS, charging, temperature, throughput and trusted service/health labels. Begin with anomaly detection and trend indicators; progress to health/RUL models only after validation. Separate measured SoH, estimated SoH and model forecasts.

### Model governance

Every model records owner, intended use, training window, dataset version, feature schema, artifact hash, metrics, segment performance, limitations, approval state and rollback version. Monitor drift, missingness and outcome error. Use shadow mode before live recommendations. Confidence is not certainty.

## Optimization and safety rules

- Hard constraints: capacity, availability, compatibility, deadlines, reserve SoC, charger/site power, connector compatibility, station policy and tenant boundaries.
- Soft objectives: cost, time, energy, wear, carbon and reliability risk with documented weights and units.
- ML predictions may modify estimates/objective inputs, never bypass feasibility constraints.
- Return solver status, objective definition, runtime, gap/bound when available, input snapshot and independent validation result.
- Distinguish feasible, optimal, time-limited and heuristic results. Never claim optimality without solver evidence.
- Show actual cost separately from risk-adjusted objective penalties.
- Keep uncertainty visible; test robust/scenario-based planning for uncertain energy and station availability.

## Security and governance

Introduce organizations and memberships with explicit roles; enforce tenant scope in every data path and test cross-tenant isolation. Protect admin/configuration actions with role checks and audit records. Replace process-local login throttling for multi-worker deployments. Plan token revocation/refresh rotation, session lifecycle, secrets management, least privilege, dependency scanning, backup/restore drills and privacy/retention review. Do not migrate production data or change destructive defaults without a migration and rollback plan.

## Delivery sequence and gates

| Phase | Outcome | Exit gate |
|---|---|---|
| 0. Baseline audit | Inventory routes, schemas, models, tests, UI, deployment and risks | Reproducible baseline and prioritized issue register |
| 1. Design system + shell | Hybrid visual language, navigation, responsive accessible shell | Existing workflows remain reachable; build/typecheck pass |
| 2. Domain/API hardening | Contracts, tenant-aware services, migrations, auth/RBAC, audit | Security/migration tests pass; no cross-tenant access |
| 3. ML data foundation | Event/feature contracts and dataset versioning | Reproducible dataset and leakage checks |
| 4. Energy ML shadow mode | Baselines, model evaluation, inference contract | Beats baseline on agreed holdout segments with calibrated intervals; otherwise baseline remains authoritative |
| 5. Forecasting + trust | Charging forecast and evidence-aware station reliability | Forecast evaluation and station false-safe policy accepted |
| 6. Optimizer integration | Prediction-aware objective with hard constraints | Regression, feasibility and small-instance oracle tests pass |
| 7. Digital twin + insights | Scenario runner and explainable reports | Reproducible snapshots; no fabricated live state |
| 8. Production readiness | Deployment, observability, backup, load/security tests, runbooks | Release checklist signed off; rollback rehearsed |

## Engineering rules

1. Work on `production-transformation`; do not push directly to `master`.
2. Inspect before editing; keep changes small and reviewable.
3. Preserve existing API behavior unless a versioned migration is provided.
4. Add tests with every domain, security, ML or UI behavior change.
5. Never fabricate telemetry, labels, verification, model metrics or test results.
6. Keep experimental models behind feature flags and shadow mode.
7. Update documentation as implementation decisions become real.
8. Report exactly what changed, what was tested, what failed and what remains blocked.

## First implementation milestone

Complete a repository-wide baseline audit and establish the shared UI foundation before large page rewrites. Then implement one vertical slice end-to-end: **trip energy prediction in shadow mode**, with a physics baseline, dataset contract, evaluation report, model metadata, API response schema and a UI panel clearly labelled experimental until it passes its release gate.
