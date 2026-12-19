"""Persist and execute bounded regional ingestion jobs in a worker thread."""

from __future__ import annotations

import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import BACKEND_DIR
from .models import IngestionJob
from .security import ApiError

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ever-ingest")
_MAX_RETAINED_JOBS = 100
_MAX_ACTIVE_JOBS = 20


def submit_ingestion(
    db: Session, user_id: int, sources: list[str], region: dict[str, Any]
) -> dict[str, Any]:
    active = db.scalar(
        select(IngestionJob.id).where(IngestionJob.status.in_(("queued", "running"))).limit(1)
    )
    active_count = db.query(IngestionJob).filter(IngestionJob.status.in_(("queued", "running"))).count()
    if active and active_count >= _MAX_ACTIVE_JOBS:
        raise ApiError(429, "RATE_LIMITED", "The ingestion queue is full; retry after a job completes.")

    job = IngestionJob(
        id=uuid.uuid4().hex,
        user_id=user_id,
        status="queued",
        sources=list(sources),
        region=dict(region),
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    _prune_completed_jobs(db)
    _executor.submit(_run_job, job.id)
    return _public_job(job)


def ingestion_status(db: Session) -> dict[str, list[dict[str, Any]]]:
    jobs = db.scalars(
        select(IngestionJob).order_by(IngestionJob.submitted_at.desc()).limit(_MAX_RETAINED_JOBS)
    ).all()
    return {"jobs": [_public_job(job) for job in jobs]}


def resume_pending_ingestions(db: Session) -> None:
    jobs = db.scalars(
        select(IngestionJob).where(IngestionJob.status.in_(("queued", "running")))
    ).all()
    for job in jobs:
        job.status = "queued"
    db.commit()
    for job in jobs:
        _executor.submit(_run_job, job.id)


def _public_job(job: IngestionJob) -> dict[str, Any]:
    return {
        "job_id": job.id,
        "status": job.status,
        "sources": job.sources,
        "submitted_at": job.submitted_at,
        "completed_at": job.completed_at,
        "error": job.error,
        "report": job.report,
    }


def _prune_completed_jobs(db: Session) -> None:
    completed_ids = db.scalars(
        select(IngestionJob.id)
        .where(IngestionJob.status.in_(("succeeded", "failed")))
        .order_by(IngestionJob.submitted_at.desc())
        .offset(_MAX_RETAINED_JOBS)
    ).all()
    if completed_ids:
        db.query(IngestionJob).filter(IngestionJob.id.in_(completed_ids)).delete(
            synchronize_session=False
        )
        db.commit()


def _set_job(job_id: str, **changes: Any) -> None:
    from .db import SessionLocal

    with SessionLocal() as db:
        job = db.get(IngestionJob, job_id)
        if job is None:
            return
        for key, value in changes.items():
            setattr(job, key, value)
        db.commit()


def _run_job(job_id: str) -> None:
    from .db import SessionLocal

    with SessionLocal() as db:
        job = db.get(IngestionJob, job_id)
        if job is None:
            return
        job.status = "running"
        sources = list(job.sources)
        region = dict(job.region)
        db.commit()

    try:
        for source in sources:
            if source == "regional_json":
                continue
            args = [sys.executable, "-m", f"scripts.fetch_{source}", "--state", region["state"]]
            if region.get("city"):
                args.extend(("--city", region["city"]))
            completed = subprocess.run(
                args,
                cwd=BACKEND_DIR,
                capture_output=True,
                text=True,
                timeout=360,
                check=False,
            )
            if completed.returncode:
                detail = (completed.stderr or completed.stdout).strip().splitlines()
                raise RuntimeError(detail[-1] if detail else f"{source} fetch failed")

        from .ingest_regional import import_records, load_files

        with SessionLocal() as db:
            report = import_records(db, load_files())
        _set_job(
            job_id,
            status="succeeded",
            completed_at=datetime.now(timezone.utc),
            report=report,
        )
    except subprocess.TimeoutExpired:
        _set_job(
            job_id,
            status="failed",
            error="Source request exceeded the 6 minute timeout.",
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        _set_job(
            job_id,
            status="failed",
            error=str(exc)[:500],
            completed_at=datetime.now(timezone.utc),
        )
