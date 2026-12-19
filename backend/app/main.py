import uuid
import json
import logging
import time
from contextlib import asynccontextmanager

import httpx  # noqa: F401  (reserved for optional geocoding/OSRM clients in later phases)
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api import admin, auth, data, fleet, planning, charging, regional
from .config import FRONTEND_DIST, settings
from .db import SessionLocal
from .security import ApiError
from .services import seed_all

STATUS_ERROR_CODES = {
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "VALIDATION_ERROR",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL",
    501: "UPSTREAM_UNAVAILABLE",
    503: "UPSTREAM_UNAVAILABLE",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .migrations import upgrade_schema
    upgrade_schema()
    from .ingest_regional import import_records, load_files

    with SessionLocal() as db:
        if settings.app_env != "production":
            seed_all(db, reset=False)
        # Bundled MP/Maharashtra datasets are validated, idempotent and local.
        import_records(db, load_files())
    from .ingestion_jobs import resume_pending_ingestions

    with SessionLocal() as db:
        resume_pending_ingestions(db)
    yield

app = FastAPI(title="EVer API", version="1.0.0", lifespan=lifespan)
request_logger = logging.getLogger("ever.requests")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_version_and_request_id(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex[:8]
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-API-Version"] = "1.0"
        response.headers["X-Request-ID"] = request.state.request_id
        return response
    finally:
        request_logger.info(json.dumps({
            "request_id": request.state.request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        }))


def _envelope(request: Request, status_code: int, code: str, message: str, fields: dict | None = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex[:8]
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "fields": fields, "request_id": request_id}},
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return _envelope(request, exc.status_code, exc.code, exc.message, exc.fields)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    fields: dict[str, str] = {}
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        key = ".".join(location) if location else "request"
        fields[key] = str(error.get("msg", "invalid value"))
    return _envelope(request, 422, "VALIDATION_ERROR", "Check the highlighted fields.", fields)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = STATUS_ERROR_CODES.get(exc.status_code, "INTERNAL")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return _envelope(request, exc.status_code, code, message)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return _envelope(request, 500, "INTERNAL", "An unexpected error occurred.")


app.include_router(auth.router, prefix="/api")
app.include_router(fleet.router, prefix="/api")
app.include_router(data.router, prefix="/api")
app.include_router(planning.router, prefix="/api")
app.include_router(charging.router, prefix="/api")
app.include_router(regional.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/", include_in_schema=False)
def root_redirect():
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    return RedirectResponse(url="/docs")


@app.api_route(
    "/api/{full_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    include_in_schema=False,
)
def api_not_found(full_path: str, request: Request):
    return _envelope(request, 404, "NOT_FOUND", "API path not found.")


def _register_spa_or_not_found():
    dist = FRONTEND_DIST
    index = dist / "index.html"
    if dist.is_dir() and index.is_file():
        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str, request: Request):
            if full_path == "api" or full_path.startswith("api/"):
                return _envelope(request, 404, "NOT_FOUND", "API path not found.")
            dist_root = dist.resolve()
            if full_path:
                candidate = (dist / full_path).resolve()
                try:
                    candidate.relative_to(dist_root)
                except ValueError:
                    return _envelope(request, 404, "NOT_FOUND", "Resource not found.")
                if candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(index)
    else:
        @app.get("/{full_path:path}", include_in_schema=False)
        def not_found(full_path: str, request: Request):
            return _envelope(request, 404, "NOT_FOUND", "Resource not found.")


_register_spa_or_not_found()
