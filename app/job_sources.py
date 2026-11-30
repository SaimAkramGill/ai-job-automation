from __future__ import annotations

import csv
import io
import ipaddress
import socket
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from xml.etree import ElementTree

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import JobPosting, JobSource, JobSourceRun, User, utc_now
from app.connectors import CONNECTORS, ConnectorError, NormalizedJob, detect_connector
from app.job_source_schemas import ImportResult, PostingRead, SourceCreate, SourceRead

router = APIRouter(prefix=f"{settings.api_v1_prefix}/job-sources", tags=["job sources"])


def _owned_source(db: Session, user_id: int, source_id: int) -> JobSource:
    source = db.scalar(select(JobSource).where(JobSource.id == source_id, JobSource.user_id == user_id))
    if source is None:
        raise HTTPException(404, "Source not found")
    return source


def _normalize_location(value: str) -> str:
    return (value or "").strip()[:500]


def _upsert(db: Session, user_id: int, source_id: int | None, item: NormalizedJob) -> str:
    if not item.title.strip():
        return "skipped"
    ext = item.external_id.strip() or item.content_hash
    existing = db.scalar(select(JobPosting).where(
        JobPosting.user_id == user_id,
        JobPosting.source_id == source_id,
        JobPosting.external_id == ext,
    ))
    if existing is None and item.apply_url:
        existing = db.scalar(select(JobPosting).where(
            JobPosting.user_id == user_id, JobPosting.canonical_url == item.apply_url
        ))
    values = dict(
        source_id=source_id, external_id=ext, title=item.title[:300],
        company=item.company[:300], location=_normalize_location(item.location),
        workplace_type=item.workplace_type or "unspecified",
        employment_type=item.employment_type[:120], description=item.description,
        apply_url=item.apply_url[:2000], canonical_url=item.apply_url[:2000],
        published_at=item.published_at, content_hash=item.content_hash,
        raw_payload=item.raw or {}, is_active=True, last_seen_at=utc_now(),
    )
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
        return "updated"
    db.add(JobPosting(user_id=user_id, **values))
    return "imported"


def _sync_source(db: Session, source: JobSource) -> dict:
    run = JobSourceRun(source_id=source.id, user_id=source.user_id, status="running", started_at=utc_now())
    db.add(run)
    db.commit()
    try:
        connector = CONNECTORS.get(source.connector_type)
        if connector is None:
            raise ConnectorError(f"No automatic connector for '{source.connector_type}'. Add jobs by URL or import a file.")
        import asyncio
        items = asyncio.run(connector.fetch(source.config or {}))
        counts = {"imported": 0, "updated": 0, "skipped": 0}
        for item in items:
            counts[_upsert(db, source.user_id, source.id, item)] += 1
        stale_before = utc_now() - timedelta(days=30)
        db.query(JobPosting).filter(
            JobPosting.user_id == source.user_id,
            JobPosting.source_id == source.id,
            JobPosting.last_seen_at.is_not(None),
            JobPosting.last_seen_at < stale_before,
        ).update({"is_active": False}, synchronize_session=False)
        source.health_status, source.last_error = "healthy", None
        source.last_synced_at = utc_now()
        run.status, run.finished_at, run.result_summary = "success", utc_now(), counts
        db.commit()
        return counts
    except Exception as exc:
        db.rollback()
        source = db.get(JobSource, source.id)
        run = db.get(JobSourceRun, run.id)
        if run is not None:
            run.status, run.finished_at, run.error = "failed", utc_now(), str(exc)[:1000]
        source.health_status, source.last_error = "error", str(exc)[:1000]
        db.commit()
        raise HTTPException(502, f"Source sync failed: {str(exc)[:300]}")


def _validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(400, "Only public HTTPS URLs are accepted")
    host = parsed.hostname.lower()
    if host in {"localhost"} or host.endswith((".localhost", ".local", ".internal")):
        raise HTTPException(400, "Private network hosts are not allowed")
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])
            if not ip.is_global:
                raise HTTPException(400, "Private or non-public network addresses are not allowed")
    except socket.gaierror:
        raise HTTPException(400, "Could not resolve source host")


@router.post("", response_model=SourceRead, status_code=201)
def create_source(payload: SourceCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    url = str(payload.base_url) if payload.base_url else None
    config = dict(payload.config)
    connector_type = payload.connector_type.lower()
    if connector_type == "career_page" and url:
        detected, inferred = detect_connector(url)
        if detected:
            connector_type, config = detected, {**inferred, **config}
    if connector_type not in {*CONNECTORS.keys(), "career_page", "rss", "manual_url"}:
        raise HTTPException(400, "Unsupported connector type")
    if url:
        _validate_public_url(url)
    source = JobSource(user_id=user.id, name=payload.name, connector_type=connector_type,
                       base_url=url, config=config, enabled=payload.enabled,
                       health_status="pending")
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.get("", response_model=list[SourceRead])
def list_sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(JobSource).where(JobSource.user_id == user.id).order_by(JobSource.created_at.desc())))


@router.delete("/{source_id}", status_code=204)
def delete_source(source_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    source = _owned_source(db, user.id, source_id)
    db.delete(source)
    db.commit()


@router.post("/{source_id}/sync")
def sync_source(source_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    source = _owned_source(db, user.id, source_id)
    if not source.enabled:
        raise HTTPException(409, "Source is disabled")
    return _sync_source(db, source)


@router.get("/jobs", response_model=list[PostingRead])
def list_postings(q: str | None = None, country: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(JobPosting).where(JobPosting.user_id == user.id, JobPosting.is_active.is_(True))
    if q:
        pattern = f"%{q[:100]}%"
        stmt = stmt.where((JobPosting.title.ilike(pattern)) | (JobPosting.company.ilike(pattern)) | (JobPosting.description.ilike(pattern)))
    if country:
        stmt = stmt.where(JobPosting.location.ilike(f"%{country[:80]}%"))
    return list(db.scalars(stmt.order_by(JobPosting.published_at.desc().nullslast(), JobPosting.created_at.desc()).limit(1000)))


@router.post("/url", response_model=PostingRead, status_code=201)
def add_job_url(url: str, title: str = "", company: str = "", location: str = "", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _validate_public_url(url)
    detected, config = detect_connector(url)
    if detected:
        # A specific ATS posting URL is saved as a user-supplied job; board sync is configured separately.
        item = NormalizedJob(external_id=url, title=title or "Review job details", company=company,
                             location=location, apply_url=url, description="")
    else:
        item = NormalizedJob(external_id=url, title=title or "Review job details", company=company,
                             location=location, apply_url=url)
    _upsert(db, user.id, None, item)
    db.commit()
    return db.scalar(select(JobPosting).where(JobPosting.user_id == user.id, JobPosting.canonical_url == url))


@router.post("/import", response_model=ImportResult)
async def import_jobs(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "Import file exceeds 10 MiB")
    filename = (file.filename or "").lower()
    try:
        if filename.endswith(".csv"):
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        elif filename.endswith((".xlsx", ".xlsm")):
            wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            ws = wb.active
            values = list(ws.iter_rows(values_only=True))
            headers = [str(x or "").strip().lower() for x in values[0]]
            rows = [dict(zip(headers, row)) for row in values[1:]]
        else:
            raise HTTPException(400, "Use CSV or XLSX")
    except (UnicodeDecodeError, ValueError, IndexError) as exc:
        raise HTTPException(400, "Could not parse import file") from exc
    counts = {"imported": 0, "updated": 0, "skipped": 0}
    for row in rows[:10000]:
        row = {str(k).strip().lower(): v for k, v in row.items()}
        item = NormalizedJob(
            external_id=str(row.get("external_id") or row.get("id") or row.get("url") or row.get("apply_url") or ""),
            title=str(row.get("title") or "").strip(), company=str(row.get("company") or ""),
            location=str(row.get("location") or ""), workplace_type=str(row.get("workplace_type") or "unspecified"),
            employment_type=str(row.get("employment_type") or ""), description=str(row.get("description") or ""),
            apply_url=str(row.get("apply_url") or row.get("url") or ""),
        )
        counts[_upsert(db, user.id, None, item)] += 1
    db.commit()
    return ImportResult(**counts)


@router.get("/export.xlsx")
def export_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"
    ws.append(["Title", "Company", "Location", "Workplace type", "Employment type", "Description", "Apply URL", "Published at", "Active"])
    for job in db.scalars(select(JobPosting).where(JobPosting.user_id == user.id).order_by(JobPosting.created_at.desc())):
        ws.append([job.title, job.company, job.location, job.workplace_type, job.employment_type, job.description, job.apply_url, job.published_at.isoformat() if job.published_at else "", job.is_active])
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return StreamingResponse(output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": 'attachment; filename="jobpilot-jobs.xlsx"'})


@router.get("/{source_id}/runs")
def source_runs(source_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    source = _owned_source(db, user.id, source_id)
    runs = db.scalars(select(JobSourceRun).where(
        JobSourceRun.source_id == source.id,
        JobSourceRun.user_id == user.id,
    ).order_by(JobSourceRun.started_at.desc()).limit(30))
    return [{"id": run.id, "status": run.status, "started_at": run.started_at,
             "finished_at": run.finished_at, "result_summary": run.result_summary,
             "error": run.error} for run in runs]
