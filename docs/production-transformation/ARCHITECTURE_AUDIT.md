# Architecture audit — EVer

## Current structure observed

- `frontend/src/app`: application providers and route composition.
- `frontend/src/components/layout`: top navigation and application shell.
- `frontend/src/pages`: feature pages including fleet overview, route planning, fleet optimization, battery advisor, charging planner and ecosystem.
- `frontend/src/services`: frontend API service modules.
- `backend/app/api`: FastAPI routers for auth, fleet, data, planning, charging, regional and admin operations.
- `backend/app/core`: calculation, advisor, station trust and analytics domain logic.
- `backend/app/optimizer`: route/fleet solver and post-processing.
- `backend/app/services`: routing, charging scheduler and supporting integrations.
- `backend/app/models.py` and `schemas.py`: SQLAlchemy persistence and Pydantic API contracts.
- Alembic migrations and PostgreSQL driver are present in the dependency set.

## Architectural strengths to preserve

1. Existing domain logic is already separated from API router modules in several areas.
2. OR-Tools is available as the deterministic optimizer.
3. API schemas provide typed request/response boundaries.
4. Vehicle and delivery records have user ownership fields.
5. Station records preserve source, confidence, availability and verification metadata.
6. Frontend service modules provide a natural boundary for typed API calls.

## Gaps and target boundaries

| Domain | Current observed boundary | Target |
|---|---|---|
| Identity | User identity + simple role | Organization, membership, scoped role and session lifecycle |
| Fleet | User-owned vehicles and deliveries | Organization-scoped fleet, vehicle telemetry and immutable events |
| Energy | Calculation helpers and planning endpoints | Versioned energy model, units, uncertainty and calibration |
| Optimization | OR-Tools solver modules | Explicit objective profiles, solver metadata and independent validator |
| Battery | Heuristic wear and advisor calculations | Measured vs estimated vs predicted health and validated lifecycle data |
| Infrastructure | Station directory + reports + verification | Evidence lifecycle, freshness, connector and access state contracts |
| ML | No validated model lifecycle established | Dataset, feature, training, evaluation, registry, inference and monitoring modules |
| Scenarios | Existing what-if functionality | Reproducible digital-twin snapshots and scenario comparisons |
| Operations | Startup hooks, request IDs and health endpoints | Metrics, traces, background job orchestration, backups and release runbooks |

## Recommended modular-monolith boundaries

Keep one deployable backend for now, but enforce dependency direction:

- API routers validate requests and call application services.
- Application services orchestrate domain operations and persistence.
- Domain modules own calculations, constraints and policy.
- ML modules produce prediction objects only; they do not mutate fleet state.
- Optimizer consumes explicit prediction/estimate inputs and returns solver metadata.
- Independent validators check all hard constraints after solver output.
- Infrastructure adapters isolate external map, telemetry, charging and carbon providers.
- Repositories/services enforce organization scope centrally rather than relying on each route author to remember it.

## Deployment evolution

PostgreSQL is already represented in dependencies and should be the production persistence target after migration testing. Retain SQLite for fast local tests if supported. Introduce Redis/background workers only for measured need (long-running ingestion, forecasts, training and scenario execution). Do not split into microservices until scaling, isolation or team ownership makes that tradeoff necessary.

## Immediate follow-up

1. Complete endpoint authorization inventory and cross-user tests.
2. Define organization/membership migration with a backward-compatible rollout.
3. Extract semantic design tokens and retire broad CSS selector overrides.
4. Define event/feature contracts before model training.
5. Add solver result metadata and independent feasibility validation.
6. Add operational metrics and migration/startup coordination.
