# EVision 2.0 — Frontend ⇄ Backend Integration Rules

> **TECHNEX-26 · PS ID: R2** · Applies to everyone. The backend and frontend run locally on the **same PC**; the frontend lives in `frontend/` and is built against `contract/` fixtures and `openapi.json`. If a rule here conflicts with any other doc, **this file and the contract win**.

---

## 0. The one-line rule

> **The contract is the boss.** Neither side changes the wire format alone, and neither side guesses what the other side sends.

---

## 1. Source of truth (in priority order)

| # | Artifact | Location | Who writes it |
|---|---|---|---|
| 1 | **`contract/openapi.json`** — generated from the running FastAPI app, committed | `contract/` | Backend (M2), by running the export command |
| 2 | **`contract/enums.json`** — every enum value used on the wire | `contract/` | Changed only through a contract PR (§5) |
| 3 | **`contract/fixtures/*.json`** — example responses, validated by backend tests | `contract/` | Backend, copied from real output |
| 4 | [`api-contract.md`](api-contract.md) — human-readable explanation | repo root | Backend + Frontend together |
| 5 | `backend.md`, `frontend.md`, `architecture.md` — implementation plans | repo root | Their owners |

If #1 and #4 disagree, fix whichever is stale in the same PR. Implementation docs (#5) must follow the contract, never the other way round.

---

## 2. Ownership and folders

```
evision/                 ← one monorepo, both desktops clone it
├── backend/             owner: M1 (core, optimizer) + M2 (API, DB) + M4 (data)
├── frontend/            owner: M3
├── contract/            shared: changes only via contract PR (both approve)
├── *.md                 docs
└── CODEOWNERS           backend/ → M1,M2,M4   frontend/ → M3   contract/ → M2,M3
```

| Rule | Detail |
|---|---|
| Stay in your folder | Frontend never edits `backend/`. Backend never edits `frontend/`. |
| Shared folder | `contract/` and `*.md` rules changes need approval from **both** owners (a thumbs-up in the team chat counts). |
| One commit prefix | `fe:`, `be:`, `data:`, `contract:`, `docs:` |
| Branches | `fe/<topic>`, `be/<topic>`, `contract/<topic>`. Pull/rebase before every push. |
| Never commit | `.env`, API keys, `node_modules`, `.venv`, raw ingestion caches (`backend/app/data/raw/`). **Do** commit curated data and snapshots. |

---

## 3. Wire-format rules (summary — full list in `api-contract.md`)

| Topic | Rule |
|---|---|
| Keys and enums | `snake_case` keys, lowercase `snake_case` enum values, values only from `contract/enums.json` |
| Percent | Fields ending `_percent` are **0–100** on the wire. The backend stores 0–1 internally and converts. The frontend never sends or shows 0–1. |
| Coordinates | Always `{ "latitude", "longitude" }` objects. Never bare arrays. |
| Route geometry | GeoJSON `LineString`, coordinates **`[longitude, latitude]`**. Leaflet wants `[lat, lon]`, so convert in **one** helper: `frontend/src/utils/geo.ts → toLatLngs()`. Nowhere else. |
| IDs | Vehicles, deliveries, optimizations, users = integers. Stations and catalog entries = **strings**. |
| Unknown values | The key is always present, the value is `null`. The UI shows "Unknown". Never `0`, `""` or `"N/A"` as a stand-in. |
| Money, energy, time | `_inr` (₹), `_kwh`, `_kw`, `_km`, `_kg`, `_minutes`, `_g` (grams CO₂). Timestamps are ISO 8601 with offset. |
| Lists | `{ "items": [...], "count": n }` |
| Errors | One envelope: `{ "error": { "code", "message", "fields"? } }`. Never an HTML error page. |
| Versioning | Every response has `X-API-Version: 1.0`. `GET /api/health` reports it. |

---

## 4. Who computes what (prevents duplicate or conflicting logic)

| Concern | Backend | Frontend |
|---|---|---|
| Energy, wear, ₹, CO₂, risk, scores, rankings | ✅ computes | ❌ **never** recomputes or "fixes" them; only displays |
| Charging/swap decision | ✅ | ❌ displays the options table as returned |
| Station availability | ✅ sets `available/unavailable/unknown` from source data | ❌ never promotes `unknown` to available |
| Route geometry | ✅ returns it (or `null`) | ❌ never draws a fake road line; shows a clear message if `null` |
| External data (OCM, OSM, govt, manufacturers, geocoding, OSRM) | ✅ only the backend calls these | ❌ **never calls a third-party data API or website directly** |
| API keys and secrets | ✅ backend `.env` only | ❌ none in frontend code |
| Input validation | ✅ authoritative | ✅ friendly, matching ranges (Zod), but the backend decides |
| Labels like "estimated", "heuristic", "demo" | ✅ supplies `data_quality`, `is_heuristic`, `data_source` | ✅ must show them |

---

## 5. Changing the contract

| Change type | Process |
|---|---|
| **Additive** (new optional response field, new endpoint) | Backend adds it → re-exports `openapi.json` → adds a line to `contract/CHANGELOG.md` → posts in chat. Frontend may ignore it until ready. |
| **Breaking** (rename, remove, retype, change meaning/unit, new required request field, new enum value the UI can't render) | Raise it in chat. Both owners agree. Bump to `1.x`, update `enums.json`/`openapi.json`/`api-contract.md`/fixtures **in one PR**, log it in the CHANGELOG. Until agreed, the old shape stays. |
| **Freeze points** | Contract freeze **H1**. After **H6:30** only additive changes. **H13** hard freeze: no contract changes at all. |
| **Tie-breakers** | Data meaning and validation → backend owner decides. Presentation and UX → frontend owner decides. Log the decision in the CHANGELOG. |

Never "temporarily" work around a contract problem with a hack in your own code. Fix the contract.

---

## 6. Commands both machines use

### Backend (M2) — publish the contract
```bash
cd backend
uvicorn app.main:app --reload --port 8000
# in another terminal, from repo root:
curl http://localhost:8000/openapi.json -o contract/openapi.json
git add contract && git commit -m "contract: refresh openapi"
```
Backend tests must pass `pytest tests/test_contract.py` (§8) before pushing.

### Frontend (M3) — consume the contract
```bash
cd frontend
npm install -D openapi-typescript
```
`package.json` scripts:
```json
{
  "scripts": {
    "types:gen": "openapi-typescript ../contract/openapi.json -o src/types/api.d.ts",
    "check:contract": "npm run types:gen && tsc --noEmit"
  }
}
```
- Run `npm run types:gen` after every `git pull` that touches `contract/`.
- **Do not hand-write API types.** Import from `src/types/api.d.ts`. Enum lists for dropdowns come from `contract/enums.json`.
- Run `npm run check:contract` before every push. A type error means the frontend and contract have drifted: fix it before pushing.

---

## 7. Running the frontend and backend on one PC

| Item | Rule |
|---|---|
| Location | The frontend files are copied into this repo's `frontend/` folder on this PC and run locally. Do not edit anything inside `frontend/`; report API breaks instead. |
| Backend | Run `uvicorn app.main:app --reload --port 8000` from `backend/`. Default bind is localhost only. |
| Frontend env | `VITE_API_BASE_URL=http://localhost:8000`. |
| CORS | Backend reads `CORS_ORIGINS` from `.env` (comma-separated). Default: `http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173` (Vite dev and Vite preview). |
| Health check | Frontend calls `GET /api/health` on startup. On failure it switches to **mock mode** and shows a visible "Demo data" banner. |
| Mock mode | `VITE_USE_MOCKS=true` serves `contract/fixtures/*.json`. Fixtures are never edited by the frontend. |
| Feature flags | `GET /api/health → capabilities` tells the frontend which features are live (`auth`, `route_recommend`, `fleet_optimize`, `whatif`, `breakeven`, `catalog`, `geocode`). A missing capability means use the labelled mock for that feature only. |
| Static hosting | If `frontend/dist` exists, FastAPI serves it at `/` with an SPA fallback to `index.html`. `/api/*`, `/docs` and `/openapi.json` keep working; unknown `/api/*` paths return the JSON error envelope. If `frontend/dist` does not exist, static hosting is skipped silently. |
| Demo day | Build the frontend (`npm run build`) and serve it with `npm run preview` or from FastAPI static files. Test the full journey on this PC by **H14**. |

Env templates (commit as `.env.example`, never the real `.env`):

```env
# backend/.env.example
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173
JWT_SECRET=change-me
INGEST_USER_AGENT=EVision-Hackathon/0.1 (contact: team@example.com)
OSRM_URL=https://router.project-osrm.org
OVERPASS_URL=https://overpass-api.de/api/interpreter
NOMINATIM_URL=https://nominatim.openstreetmap.org/search

# frontend/.env.example
VITE_API_BASE_URL=http://localhost:8000
VITE_USE_MOCKS=false
```

---

## 8. Automated guards (cheap, high value)

| Guard | Where | What it catches |
|---|---|---|
| `tests/test_contract.py` — loads every `contract/fixtures/*.json` and validates response shape against the OpenAPI schemas | backend | Fixture shape drift (numeric consistency is intentionally not asserted) |
| Same test asserts `GET /openapi.json` equals the committed `contract/openapi.json` | backend | Forgetting to re-export after changing a schema |
| Same test asserts every enum in the Pydantic models equals `contract/enums.json` | backend | Enum mismatch |
| `npm run check:contract` | frontend | Frontend code using fields that no longer exist |
| Error-envelope test: forced 404/422/500 all return the JSON envelope | backend | HTML error pages breaking the frontend parser |

---

## 9. Integration checkpoints

Each checkpoint is a **10-minute sync** (call or chat) plus the listed test. If it fails, fix it before moving on.

| Hour | Checkpoint | Pass condition |
|---|---|---|
| **H1** | Contract freeze | `openapi.json`, `enums.json`, fixtures committed; both sides generated types/models from them |
| **H3** | Plumbing smoke test | Local frontend reads `GET /api/health` and `GET /api/vehicles` from `http://localhost:8000` |
| **H4** | Real shapes | `POST /api/route/recommend` returns the contract shape (stub data is fine); map draws it |
| **H5:30** | First end-to-end | Create vehicle → recommend → ranked result + map, no mocks |
| **H6:30 ⭐** | Gate (F1–F3) | See `status.md` §2 |
| **H8** | Workflow gate | Reset → optimize → compare → map, no manual DB edits |
| **H11** | Auth + data | Login, profile, vehicles scoped per user; stations and catalog come from ingested data with source badges |
| **H13** | Hard freeze | No contract changes; only bug fixes |
| **H14** | Demo machine | Full journey on the demo laptop from a clean clone |

---

## 10. Behaviour rules that prevent clashes

### Frontend must
1. Use only generated types and `enums.json`; no hand-copied field names.
2. Treat every optional field as possibly `null` and render "Unknown".
3. Label sample/demo data, heuristic wear, and estimated values using the fields the backend supplies.
4. Show each station's `source` and `last_verified_at`, plus map/data attribution (OSM, Open Charge Map data provider).
5. Mark old results **stale** when inputs change; never mix results from two different requests on screen.
6. Handle every error code in §11.

### Backend must
1. Always return the documented shape, including `null` for unknowns, and use the JSON error envelope for every failure.
2. Return percentages as 0–100 and station IDs as strings.
3. Never rename, remove or retype a field without the §5 process.
4. Keep `/api/route/recommend` under ~5 s and `/api/optimize` under ~15 s; return `status: "partial"` plus a warning instead of timing out.
5. Return `availability: "unknown"` unless a source explicitly says otherwise.
6. Keep `/api/health` accurate and cheap.

---

## 11. Error handling map

| HTTP | `error.code` | Backend sends when | Frontend does |
|---|---|---|---|
| 401 | `UNAUTHENTICATED` | Missing/expired token | Clear session, go to `/login` |
| 403 | `FORBIDDEN` | Resource belongs to another user | Show "not allowed" |
| 404 | `NOT_FOUND` | Unknown id | Show empty/not-found state |
| 409 | `CONFLICT` | e.g. vehicle is on an active job | Show the message, offer no retry |
| 422 | `VALIDATION_ERROR` | Bad input | Map `fields` to inline form errors |
| 429 | `RATE_LIMITED` | Too many calls (e.g. geocode) | Back off, show a gentle message |
| 503 | `UPSTREAM_UNAVAILABLE` | A required external service is down and no fallback exists | Show retry + keep last good result |
| 500 | `INTERNAL` | Bug | Generic error + request id |
| 200 | — with `status: "infeasible"` | No vehicle can do the job | Show reasons per vehicle (not an error) |
| 200 | — with `status: "partial"` | Some deliveries unassigned or solver time-boxed | Show results + warnings |

---

## 12. Pre-merge checklist (paste into every PR)

**Frontend PR**
- [ ] `npm run check:contract` passes
- [ ] No fields used that aren't in `api.d.ts`
- [ ] No direct calls to third-party data sites or APIs
- [ ] Demo/estimated/heuristic labels visible
- [ ] Tested against the real backend **and** mock mode

**Backend PR**
- [ ] `pytest` passes, including `test_contract.py`
- [ ] `contract/openapi.json` re-exported if any schema changed
- [ ] Added a `CHANGELOG.md` line for any contract change
- [ ] Errors use the JSON envelope; percentages 0–100; IDs typed per contract
- [ ] No secrets committed

**Contract PR**
- [ ] Both owners approved
- [ ] `openapi.json`, `enums.json`, `api-contract.md`, fixtures and CHANGELOG updated together

---

## 13. When things go wrong

| Situation | Do this |
|---|---|
| Frontend blocked because backend isn't ready | Switch that feature to mock mode; keep building against fixtures |
| A field is missing or wrong | Ask in chat with the endpoint and example; don't patch around it |
| Types fail after `git pull` | `npm run types:gen`, then fix usages; if the change was unexpected, raise it |
| Backend connection fails | Check the backend runs on port 8000 and `CORS_ORIGINS` includes the frontend origin; fall back to mock mode meanwhile |
| Something works only on one machine | Treat as a bug: check `.env`, base URL and versions |
