"""PIPE-06: pipeline audit fields and coverage/last-run status.

The pipeline writes one ``ProcessingLog`` row per run.  This module builds the
structured ``audit`` block stored alongside each run's step details and the
admin status payload used to inspect pipeline, embedding and model state
without exposing configuration values or raw driver errors.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import JobDedupeMap, JobEmbedding, JobPost, JobSkill, ProcessingLog
from ..ml.model_registry import (
    CANONICAL_EMBEDDING_DIM,
    CANONICAL_EMBEDDING_MODEL_HF,
    CANONICAL_EMBEDDING_MODEL_SHORT,
    FEATURE_CONTRACT_VERSION,
    embedding_mode,
    is_hash_fallback_active,
    load_algorithm_registry,
)

PIPELINE_PROCESS_TYPE = "pipeline_incremental"
SUCCESS_STATUSES = {"success", "ok", "completed"}
STAGE_ORDER = (
    "ingest_incremental",
    "scrape_sites",
    "post_process",
    "dedupe",
    "embed",
    "analytics",
)


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] + (values[upper] - values[lower]) * weight


def summarize_distribution(values: Iterable[Any]) -> Dict[str, Any]:
    """Return count/avg/min/max/p50/p90 for a sequence of numeric values."""
    numbers: list[float] = []
    for value in values:
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            numbers.append(number)
    numbers.sort()
    if not numbers:
        return {
            "count": 0,
            "avg": None,
            "min": None,
            "max": None,
            "p50": None,
            "p90": None,
        }
    return {
        "count": len(numbers),
        "avg": _round(sum(numbers) / len(numbers)),
        "min": _round(numbers[0]),
        "max": _round(numbers[-1]),
        "p50": _round(_percentile(numbers, 0.5) or 0.0),
        "p90": _round(_percentile(numbers, 0.9) or 0.0),
    }


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _stage_result(payload: Dict[str, Any]) -> Dict[str, Any]:
    result = payload.get("result")
    return result if isinstance(result, dict) else {}


def _stage_audit(stage: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize one pipeline stage payload into audit fields."""
    result = _stage_result(payload)
    status = str(payload.get("status") or "skipped")
    counts_in: int | None = None
    counts_out: int | None = None
    failures = 0
    degraded = 0
    extra: Dict[str, Any] = {}

    if stage == "ingest_incremental":
        successful_sources = result.get("successful_sources") or []
        degraded_sources = result.get("degraded_sources") or []
        failed_sources = result.get("failed_sources") or []
        counts_in = _as_int(result.get("total_sources"))
        if counts_in is None:
            counts_in = (
                len(successful_sources) + len(degraded_sources) + len(failed_sources)
            )
        counts_out = _as_int(payload.get("ingested"))
        if counts_out is None:
            counts_out = _as_int(result.get("ingested"))
        failures = len(failed_sources)
        degraded = len(degraded_sources)
        extra["successful_sources"] = len(successful_sources)
    elif stage == "scrape_sites":
        successful = result.get("successful_sites") or []
        degraded_sites = result.get("degraded_sites") or []
        failed_sites = result.get("failed_sites") or []
        counts_in = len(successful) + len(degraded_sites) + len(failed_sites)
        counts_out = _as_int(payload.get("inserted"))
        if counts_out is None:
            counts_out = _as_int(result.get("inserted_total"))
        failures = len(failed_sites)
        degraded = len(degraded_sites)
        extra["pages"] = _as_int(result.get("pages_total"))
    elif stage == "post_process":
        counts_in = _as_int(result.get("selected"))
        counts_out = _as_int(payload.get("processed"))
        if counts_out is None:
            counts_out = _as_int(result.get("processed"))
        failures = _as_int(payload.get("failed")) or 0
        extra["skills_created"] = _as_int(result.get("job_skills_created"))
        extra["quality"] = result.get("quality")
    elif stage == "dedupe":
        counts_in = _as_int(result.get("processed"))
        counts_out = counts_in
        failures = 0
        extra["duplicates_found"] = _as_int(result.get("duplicates_found")) or 0
        extra["auto_merged"] = _as_int(result.get("auto_merged")) or 0
        extra["resolved_pending"] = _as_int(result.get("resolved_pending")) or 0
        extra["policy"] = result.get("policy")
    elif stage == "embed":
        counts_out = _as_int(result.get("processed"))
        counts_in = _as_int(result.get("total_pending"))
        if counts_in is None:
            counts_in = counts_out
        extra["model"] = result.get("model")
    elif stage == "analytics":
        extra["message"] = result.get("message")

    duration = payload.get("duration_seconds")
    if duration is None:
        duration = result.get("duration_seconds")
    try:
        duration_value = round(float(duration), 2) if duration is not None else 0.0
    except (TypeError, ValueError):
        duration_value = 0.0

    if status == "error" and failures == 0:
        # A stage-level exception has no per-item failure count; still count
        # the run failure so auditing never reports zero failures for an error.
        failures = 1

    audit: Dict[str, Any] = {
        "status": status,
        "duration_seconds": duration_value,
        "counts_in": counts_in,
        "counts_out": counts_out,
        "failures": int(failures),
        "degraded": int(degraded),
    }
    if extra:
        audit["details"] = extra
    return audit


def collect_confidence_distribution(db: Session) -> Dict[str, Any]:
    """Quality-score and skill-confidence distributions for active jobs."""
    quality_values = [
        row[0]
        for row in db.execute(
            select(JobPost.quality_score).where(
                JobPost.is_active.is_(True),
                JobPost.quality_score.is_not(None),
            )
        ).all()
    ]
    skill_values = [row[0] for row in db.execute(select(JobSkill.confidence)).all()]
    return {
        "quality_score": summarize_distribution(quality_values),
        "skills": summarize_distribution(skill_values),
    }


def collect_dedupe_counts(db: Session) -> Dict[str, Any]:
    """Summarize duplicate map rows by status and duplicate-link count."""
    rows = db.execute(
        select(JobDedupeMap.status, func.count(JobDedupeMap.job_id)).group_by(
            JobDedupeMap.status
        )
    ).all()
    by_status = {str(status or "unknown"): int(count) for status, count in rows}
    duplicate_links = (
        db.execute(
            select(func.count(JobDedupeMap.job_id)).where(
                JobDedupeMap.job_id != JobDedupeMap.canonical_job_id
            )
        ).scalar()
        or 0
    )
    return {
        "by_status": by_status,
        "pending": by_status.get("pending", 0),
        "merged": by_status.get("merged", 0),
        "duplicate_links": int(duplicate_links),
    }


def collect_embedding_coverage(
    db: Session,
    *,
    model_name: str = CANONICAL_EMBEDDING_MODEL_SHORT,
) -> Dict[str, Any]:
    """Coverage and model/degraded state for the canonical embedding model.

    ``jobs_with_text`` uses the same predicate as incremental embedding
    generation (``description_raw IS NOT NULL``) so missing jobs are
    actionable.  Rows written under non-canonical model names are counted as
    incompatible and excluded from coverage.
    """
    payload: Dict[str, Any] = {
        "model": model_name,
        "hf_model_id": CANONICAL_EMBEDDING_MODEL_HF,
        "dimension": CANONICAL_EMBEDDING_DIM,
        "mode": embedding_mode(),
        "degraded": is_hash_fallback_active(),
    }
    try:
        active = JobPost.is_active.is_(True)
        total_active_jobs = int(
            db.execute(select(func.count(JobPost.id)).where(active)).scalar() or 0
        )
        jobs_with_text = int(
            db.execute(
                select(func.count(JobPost.id)).where(
                    active, JobPost.description_raw.is_not(None)
                )
            ).scalar()
            or 0
        )
        embedded_active_jobs = int(
            db.execute(
                select(func.count(func.distinct(JobEmbedding.job_id)))
                .join(JobPost, JobPost.id == JobEmbedding.job_id)
                .where(active, JobEmbedding.model_name == model_name)
            ).scalar()
            or 0
        )
        model_rows = db.execute(
            select(JobEmbedding.model_name, func.count(JobEmbedding.id)).group_by(
                JobEmbedding.model_name
            )
        ).all()
        rows_by_model = {str(name): int(count) for name, count in model_rows}
        incompatible_rows = sum(
            count for name, count in rows_by_model.items() if name != model_name
        )
        missing_embedded_jobs = max(jobs_with_text - embedded_active_jobs, 0)
        coverage_pct = (
            _round(embedded_active_jobs / jobs_with_text * 100, 2)
            if jobs_with_text
            else 0.0
        )
        coverage_of_active_pct = (
            _round(embedded_active_jobs / total_active_jobs * 100, 2)
            if total_active_jobs
            else 0.0
        )
        payload.update(
            {
                "total_active_jobs": total_active_jobs,
                "jobs_with_text": jobs_with_text,
                "jobs_without_text": max(total_active_jobs - jobs_with_text, 0),
                "embedded_active_jobs": embedded_active_jobs,
                "missing_embedded_jobs": missing_embedded_jobs,
                "coverage_pct": coverage_pct,
                "coverage_pct_of_active_jobs": coverage_of_active_pct,
                "rows_by_model": rows_by_model,
                "incompatible_rows": incompatible_rows,
            }
        )
    except Exception as exc:  # pragma: no cover - defensive for DB outages
        payload["error_type"] = type(exc).__name__
    return payload


def collect_model_versions() -> Dict[str, Any]:
    """Return registry versions for ranking, embeddings and feature contract."""
    try:
        registry = load_algorithm_registry()
        algorithms = registry.get("algorithms") or {}
    except Exception:  # pragma: no cover - defensive
        algorithms = {}

    ranking = algorithms.get("ranking") or {}
    embeddings = algorithms.get("embeddings") or {}
    model_path = ranking.get("model_path")
    try:
        artifact_present = bool(model_path) and Path(str(model_path)).exists()
    except OSError:  # pragma: no cover - defensive
        artifact_present = False

    return {
        "ranking": {
            "name": ranking.get("name"),
            "version": ranking.get("version"),
            "feature_contract_version": ranking.get("feature_contract_version")
            or FEATURE_CONTRACT_VERSION,
            "trained_at": ranking.get("trained_at"),
            "artifact_present": artifact_present,
            "eval_metrics": ranking.get("eval_metrics") or {},
        },
        "embeddings": {
            "name": embeddings.get("name") or CANONICAL_EMBEDDING_MODEL_SHORT,
            "hf_model_id": embeddings.get("hf_model_id")
            or CANONICAL_EMBEDDING_MODEL_HF,
            "version": embeddings.get("version"),
            "dimension": embeddings.get("dimension") or CANONICAL_EMBEDDING_DIM,
            "mode": embedding_mode(),
            "degraded": is_hash_fallback_active(),
        },
        "feature_contract": {
            "version": FEATURE_CONTRACT_VERSION,
        },
    }


def _safe_call(func, fallback_factory):
    try:
        return func()
    except Exception as exc:  # pragma: no cover - defensive
        value = fallback_factory()
        if isinstance(value, dict):
            value["error_type"] = type(exc).__name__
        return value


def build_pipeline_audit(
    db: Session,
    *,
    run_id: str,
    status: str,
    started_at: str,
    duration_seconds: float,
    steps: Dict[str, Dict[str, Any]] | None = None,
    finished_at: str | None = None,
) -> Dict[str, Any]:
    """Build the structured audit block persisted on pipeline logs."""
    steps = steps or {}
    stages = {stage: _stage_audit(stage, payload) for stage, payload in steps.items()}
    dedupe_step = stages.get("dedupe", {})
    dedupe_details = dedupe_step.get("details") or {}
    duplicates_found = int(dedupe_details.get("duplicates_found") or 0)
    auto_merged = int(dedupe_details.get("auto_merged") or 0)
    total_failures = sum(int(stage.get("failures") or 0) for stage in stages.values())

    dedupe_snapshot = _safe_call(lambda: collect_dedupe_counts(db), dict)
    dedupe_snapshot["found_this_run"] = duplicates_found
    dedupe_snapshot["merged_this_run"] = auto_merged

    embeddings = _safe_call(lambda: collect_embedding_coverage(db), dict)
    embed_step = stages.get("embed")
    if embed_step and embed_step.get("status") != "skipped":
        embeddings["run_pending"] = embed_step.get("counts_in")
        embeddings["run_processed"] = embed_step.get("counts_out")

    finished = finished_at or datetime.utcnow().isoformat()
    return {
        "run_id": run_id,
        "status": status,
        "started_at": started_at,
        "finished_at": finished,
        "duration_seconds": round(float(duration_seconds), 2),
        "stages": stages,
        "failures": total_failures,
        "duplicates": dedupe_snapshot,
        "confidence": _safe_call(lambda: collect_confidence_distribution(db), dict),
        "embeddings": embeddings,
        "models": collect_model_versions(),
    }


def _log_summary(log: ProcessingLog) -> Dict[str, Any]:
    results = log.results or {}
    details = results.get("details") if isinstance(results.get("details"), dict) else {}
    return {
        "id": log.id,
        "process_type": log.process_type,
        "status": results.get("status"),
        "run_id": results.get("run_id") or details.get("run_id"),
        "processed_at": log.processed_at.isoformat() if log.processed_at else None,
    }


def _last_pipeline_audit(logs: list[ProcessingLog]) -> Dict[str, Any] | None:
    for log in logs:
        if log.process_type != PIPELINE_PROCESS_TYPE:
            continue
        details = (log.results or {}).get("details") or {}
        audit = details.get("audit") if isinstance(details, dict) else None
        if isinstance(audit, dict):
            return audit
    return None


def get_pipeline_status(db: Session, *, recent_limit: int = 500) -> Dict[str, Any]:
    """Admin observability payload: coverage, last successful runs, models.

    Only whitelisted fields are returned; environment values, credentials,
    raw driver errors, and free-form log messages are never included.
    """
    logs = (
        db.execute(
            select(ProcessingLog)
            .order_by(ProcessingLog.processed_at.desc(), ProcessingLog.id.desc())
            .limit(recent_limit)
        )
        .scalars()
        .all()
    )
    latest_by_type: Dict[str, Dict[str, Any]] = {}
    last_success_by_type: Dict[str, Dict[str, Any]] = {}
    for log in logs:
        summary = _log_summary(log)
        latest_by_type.setdefault(log.process_type, summary)
        status = str(summary.get("status") or "").lower()
        if status in SUCCESS_STATUSES:
            last_success_by_type.setdefault(log.process_type, summary)

    embeddings = _safe_call(lambda: collect_embedding_coverage(db), dict)
    overall_status = "ok"
    if embeddings.get("degraded") or embeddings.get("error_type"):
        overall_status = "degraded"
    pipeline_latest = latest_by_type.get(PIPELINE_PROCESS_TYPE)
    pipeline_last_success = last_success_by_type.get(PIPELINE_PROCESS_TYPE)
    if pipeline_latest is None or (
        pipeline_latest.get("status") not in SUCCESS_STATUSES
    ):
        overall_status = "degraded"

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "status": overall_status,
        "pipeline": {
            "latest": pipeline_latest,
            "last_success": pipeline_last_success,
            "last_audit": _last_pipeline_audit(logs),
        },
        "last_successful_runs": last_success_by_type,
        "latest_runs": latest_by_type,
        "embeddings": embeddings,
        "models": collect_model_versions(),
        "dedupe": _safe_call(lambda: collect_dedupe_counts(db), dict),
        "confidence": _safe_call(lambda: collect_confidence_distribution(db), dict),
    }
