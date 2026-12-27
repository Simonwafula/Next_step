from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from sqlalchemy.orm import Session

from ..core.locks import (
    job_locks,
    pipeline_lock_path,
    write_lock_path as default_write_lock_path,
)
from ..ingestion.runner import run_incremental_sources
from ..ml.embeddings import run_incremental_embeddings
from ..normalization.dedupe import run_incremental_dedup
from ..scrapers.main import scrape_all_sites
from ..services.analytics import refresh_analytics_baseline
from ..services.pipeline_observability import build_pipeline_audit
from ..services.post_ingestion_processing_service import process_job_posts
from ..services.processing_log_service import (
    log_processing_event,
    update_processing_event,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipelineOptions:
    ingest_incremental: bool = True
    scrape_sites: bool = True
    post_process: bool = True
    post_process_limit: int = 2000
    post_process_source: str | None = None
    dedupe: bool = True
    dedupe_batch_size: int = 500
    dedupe_policy: str | None = None
    dedupe_auto_merge_threshold: float | None = None
    dedupe_baseline_limit: int | None = None
    embed: bool = True
    embed_batch_size: int = 100
    analytics: bool = True
    scraper_max_pages: int | None = 5
    scraper_use_postgres: bool | None = True
    strict: bool = True
    strict_degraded: bool = False
    ingestion_interval_seconds: float | int | None = None
    lock_path: str | None = None
    write_lock_path: str | None = None


def _skipped_lock_result() -> Dict[str, Any]:
    return {
        "status": "skipped",
        "reason": "skipped_lock_held",
        "duration_seconds": 0.0,
        "steps": {},
    }


def run_incremental_pipeline(db: Session, *, opts: PipelineOptions) -> Dict[str, Any]:
    """Run the production incremental pipeline (scrape/ingest -> process -> dedupe -> embed -> analytics).

    Designed to be runnable from both CLI and Celery/systemd. A non-blocking
    cross-process file lock prevents overlapping runs from mutating the same
    tables; the second caller receives ``status=skipped`` with reason
    ``skipped_lock_held``.
    """
    lock_path = Path(opts.lock_path) if opts.lock_path else pipeline_lock_path()
    shared_lock_path: Path | None
    if opts.write_lock_path:
        shared_lock_path = Path(opts.write_lock_path)
    elif opts.lock_path and not os.getenv("NEXTSTEP_WRITE_LOCK_PATH"):
        # Isolate custom lock paths (tests/side-by-side runs) beside the
        # pipeline lock instead of touching the host-wide default write lock.
        shared_lock_path = lock_path.parent / default_write_lock_path().name
    else:
        shared_lock_path = None
    with job_locks(
        "pipeline", lock_path=lock_path, write_lock=shared_lock_path
    ) as acquired:
        if not acquired:
            logger.info("Pipeline skipped: lock held at %s", lock_path)
            return _skipped_lock_result()
        return _run_locked_pipeline(db, opts=opts)


def _run_locked_pipeline(db: Session, *, opts: PipelineOptions) -> Dict[str, Any]:
    started = time.time()
    started_iso = datetime.utcnow().isoformat()
    run_id = uuid.uuid4().hex
    steps: Dict[str, Dict[str, Any]] = {}
    status = "success"
    log_id: int | None = None

    def _audit_snapshot() -> Dict[str, Any]:
        try:
            return build_pipeline_audit(
                db,
                run_id=run_id,
                status=status,
                started_at=started_iso,
                finished_at=datetime.utcnow().isoformat(),
                duration_seconds=time.time() - started,
                steps=steps,
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Failed to build pipeline audit snapshot: %s", exc)
            return {"run_id": run_id, "status": status}

    def _details() -> Dict[str, Any]:
        return {"run_id": run_id, "steps": steps, "audit": _audit_snapshot()}

    # Create the audit row before touching pipeline data so a crash mid-run
    # still leaves a trace with a stable run_id and the last completed stage.
    try:
        initial_log = log_processing_event(
            db,
            process_type="pipeline_incremental",
            status="running",
            message=f"Pipeline started (run_id={run_id})",
            details={"run_id": run_id, "steps": steps},
            run_id=run_id,
        )
        log_id = initial_log.id
    except Exception as exc:
        logger.warning("Failed to start pipeline processing log: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass

    def _persist_progress(last_step: str) -> None:
        if log_id is None:
            return
        if status == "error":
            progress_status = "error"
        elif status == "degraded":
            progress_status = "degraded"
        else:
            progress_status = "running"
        try:
            update_processing_event(
                db,
                log_id,
                status=progress_status,
                message=f"Pipeline {progress_status} after {last_step}",
                details=_details(),
                run_id=run_id,
            )
        except Exception as exc:
            logger.warning("Failed to update pipeline processing log: %s", exc)
            try:
                db.rollback()
            except Exception:
                pass

    def _record(step: str, payload: Dict[str, Any]) -> None:
        nonlocal status
        payload["run_id"] = run_id
        payload["stage"] = step
        steps[step] = payload
        step_status = payload.get("status")
        if step_status == "error":
            status = "error"
        elif step_status == "degraded" and status != "error":
            status = "degraded"
        _persist_progress(step)

    def _normalize_status(raw_status: Any) -> str:
        value = str(raw_status or "success").lower()
        if value in {"success", "degraded", "error", "skipped"}:
            return value
        if value in {"completed", "ok"}:
            return "success"
        return "error"

    # Step 1: Incremental ingestion from configured sources.yaml.
    # Later stages still run after a failed/degraded source step so each stage
    # is auditable in the log; strict mode fails the run at completion.
    if opts.ingest_incremental:
        step_started = time.time()
        try:
            if opts.ingestion_interval_seconds is None:
                ingest_report = run_incremental_sources(db)
            else:
                ingest_report = run_incremental_sources(
                    db, min_interval_seconds=opts.ingestion_interval_seconds
                )
            if isinstance(ingest_report, dict):
                ingest_status = _normalize_status(ingest_report.get("status"))
                ingested = int(ingest_report.get("ingested") or 0)
                ingest_payload = {
                    "status": ingest_status,
                    "ingested": ingested,
                    "result": ingest_report,
                }
                if ingest_status != "success":
                    ingest_payload["error"] = (
                        ingest_report.get("error")
                        or f"ingestion {ingest_status}: "
                        f"failed={ingest_report.get('failed_sources', [])}"
                    )
                ingest_payload["duration_seconds"] = round(
                    time.time() - step_started, 2
                )
                _record("ingest_incremental", ingest_payload)
            else:
                _record(
                    "ingest_incremental",
                    {
                        "status": "success",
                        "ingested": int(ingest_report or 0),
                        "duration_seconds": round(time.time() - step_started, 2),
                    },
                )
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            _record(
                "ingest_incremental",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("ingest_incremental", {"status": "skipped", "duration_seconds": 0.0})

    # Step 2: Scrape configured HTML sites (SiteSpider). This step writes directly to app DB
    # when scraper_use_postgres is True.
    if opts.scrape_sites:
        step_started = time.time()
        try:
            scrape_result = scrape_all_sites(
                use_postgres=opts.scraper_use_postgres,
                max_pages=opts.scraper_max_pages,
            )
            scrape_status = _normalize_status(
                scrape_result.get("status")
                if isinstance(scrape_result, dict)
                else "success"
            )
            scrape_payload = {
                "status": scrape_status,
                "inserted": int(
                    (scrape_result or {}).get("inserted_total") or 0
                    if isinstance(scrape_result, dict)
                    else 0
                ),
                "result": scrape_result,
            }
            if scrape_status != "success":
                scrape_payload["error"] = (
                    f"scrape failed: failed={scrape_result.get('failed_sites', [])}"
                    if isinstance(scrape_result, dict)
                    else "scrape failed"
                )
            scrape_payload["duration_seconds"] = round(time.time() - step_started, 2)
            _record("scrape_sites", scrape_payload)
        except Exception as exc:
            _record(
                "scrape_sites",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("scrape_sites", {"status": "skipped", "duration_seconds": 0.0})

    # Step 3: Deterministic post-ingestion processing (title_norm, skills, entities, quality_score).
    if opts.post_process:
        step_started = time.time()
        try:
            process_result = process_job_posts(
                db,
                source=opts.post_process_source,
                limit=int(opts.post_process_limit),
                only_unprocessed=True,
                dry_run=False,
            )
            process_status = _normalize_status(
                process_result.get("status")
                if isinstance(process_result, dict)
                else "success"
            )
            process_payload = {
                "status": process_status,
                "processed": int(
                    process_result.get("processed") or 0
                    if isinstance(process_result, dict)
                    else 0
                ),
                "failed": int(
                    process_result.get("failed") or 0
                    if isinstance(process_result, dict)
                    else 0
                ),
                "result": process_result,
            }
            if process_status != "success":
                process_payload["error"] = (
                    f"post-process {process_status}: "
                    f"failed={process_result.get('failed', 0)}"
                    if isinstance(process_result, dict)
                    else "post-process failed"
                )
            process_payload["duration_seconds"] = round(time.time() - step_started, 2)
            _record("post_process", process_payload)
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            _record(
                "post_process",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("post_process", {"status": "skipped", "duration_seconds": 0.0})

    # Step 4: Incremental deduplication.
    if opts.dedupe:
        step_started = time.time()
        try:
            dedupe_result = run_incremental_dedup(
                db,
                batch_size=int(opts.dedupe_batch_size),
                duplicate_policy=opts.dedupe_policy,
                auto_merge_threshold=opts.dedupe_auto_merge_threshold,
                baseline_limit=opts.dedupe_baseline_limit,
            )
            _record(
                "dedupe",
                {
                    "status": "success",
                    "result": dedupe_result,
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            _record(
                "dedupe",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("dedupe", {"status": "skipped", "duration_seconds": 0.0})

    # Step 5: Incremental embeddings.
    if opts.embed:
        step_started = time.time()
        try:
            embed_result = run_incremental_embeddings(
                db, batch_size=int(opts.embed_batch_size)
            )
            _record(
                "embed",
                {
                    "status": "success",
                    "result": embed_result,
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            _record(
                "embed",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("embed", {"status": "skipped", "duration_seconds": 0.0})

    # Step 6: Refresh analytics baselines.
    if opts.analytics:
        step_started = time.time()
        try:
            analytics_result = refresh_analytics_baseline(db)
            _record(
                "analytics",
                {
                    "status": "success",
                    "result": analytics_result,
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            _record(
                "analytics",
                {
                    "status": "error",
                    "error": str(exc),
                    "duration_seconds": round(time.time() - step_started, 2),
                },
            )
    else:
        _record("analytics", {"status": "skipped", "duration_seconds": 0.0})

    duration_s = round(time.time() - started, 2)
    finished_iso = datetime.utcnow().isoformat()
    audit = _audit_snapshot()
    result: Dict[str, Any] = {
        "status": status,
        "run_id": run_id,
        "started_at": started_iso,
        "finished_at": finished_iso,
        "duration_seconds": duration_s,
        "steps": steps,
        "audit": audit,
    }

    # Finalize the single audit row for this run (best effort).
    if log_id is not None:
        try:
            update_processing_event(
                db,
                log_id,
                status=status,
                message=f"Pipeline completed with status={status}",
                details=result,
                run_id=run_id,
            )
        except Exception as exc:
            logger.warning("Failed to finalize pipeline processing log: %s", exc)
            try:
                db.rollback()
            except Exception:
                pass
    else:
        try:
            log_processing_event(
                db,
                process_type="pipeline_incremental",
                status=status,
                message=f"Pipeline completed with status={status}",
                details=result,
                run_id=run_id,
            )
        except Exception as exc:
            logger.warning("Failed to write processing log for pipeline: %s", exc)

    # Strict mode fails on hard errors. Partial source failures (``degraded``)
    # remain visible in the log and returned summary without aborting the run;
    # set ``strict_degraded=True`` to fail on those as well.
    should_fail = status == "error" or (
        status == "degraded" and getattr(opts, "strict_degraded", False)
    )
    if opts.strict and should_fail:
        # Keep the summary for debugging in callers, but fail at completion.
        raise RuntimeError(f"pipeline_incremental failed: {result}")

    return result
