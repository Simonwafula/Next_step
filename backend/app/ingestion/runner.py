from datetime import datetime
import logging
import os
import time
import yaml

from sqlalchemy.orm import Session

from .connectors.greenhouse import ingest_greenhouse
from .connectors.lever import ingest_lever
from .connectors.rss import ingest_rss
from .connectors.html_generic import ingest_html_generic
from .connectors.gov_careers import ingest_gov_careers
from .connectors.tender_rss import ingest_tender_rss
from .connectors.telegram import ingest_telegram
from .telemetry import collect_source_telemetry
from ..db.models import IngestionState

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATHS = [
    os.path.join(os.path.dirname(__file__), "sources.yaml"),
    os.path.join(os.path.dirname(__file__), "government_sources.yaml"),
]

GOV_CONFIG_PATH = DEFAULT_CONFIG_PATHS[1]


def _load_sources(config_paths=None):
    sources = []
    for path in config_paths or DEFAULT_CONFIG_PATHS:
        if not os.path.exists(path):
            continue
        with open(path, "r") as f:
            cfg = yaml.safe_load(f) or {}
        sources.extend(cfg.get("sources", []))
    return sources


def _source_key(src: dict) -> str:
    return str(src.get("name") or src.get("org") or src.get("url") or src.get("type"))


def is_source_enabled(src: dict) -> bool:
    """Only crawl sources marked Active/Verified.

    Government YAML uses labels such as "Active", "Verified (Active)", and
    "Verified" for usable entries, and "Unverified" / "Unverified (to crawl)"
    for guessed URLs that have not been verified.
    """
    raw_status = src.get("status")
    if raw_status is None:
        return True
    status = str(raw_status).strip().lower()
    if not status or status in {"none", "nan", "null"}:
        return True
    if any(
        marker in status
        for marker in ("unverified", "inactive", "disabled", "paused", "archived")
    ):
        return False
    return "active" in status or "verified" in status


def _record_state(
    db: Session,
    source_key: str,
    count: int,
    status: str | None = None,
    *,
    meta: dict | None = None,
):
    state = (
        db.query(IngestionState)
        .filter(IngestionState.source_key == source_key)
        .one_or_none()
    )
    if not state:
        state = IngestionState(source_key=source_key)
        db.add(state)
    state.last_run_at = datetime.utcnow()
    state.last_count = count
    state.status = status
    if meta is not None:
        merged = dict(state.meta_json or {})
        merged["last_run"] = meta
        state.meta_json = merged
    db.commit()


def _run_source(db: Session, src: dict, stats: dict | None = None) -> int:
    stype = src.get("type")
    if stype == "greenhouse":
        return ingest_greenhouse(db, **src)
    if stype == "lever":
        return ingest_lever(db, **src)
    if stype == "rss":
        return ingest_rss(db, **src)
    if stype == "html_generic":
        return ingest_html_generic(db, **src)
    if stype == "gov_careers":
        return ingest_gov_careers(db, **{**src, "_stats": stats})
    if stype == "tender_rss":
        return ingest_tender_rss(db, **src)
    if stype == "telegram":
        return ingest_telegram(db, **src)
    return 0


def _exception_http_status(exc: Exception) -> int | None:
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    if code is None:
        code = getattr(exc, "status_code", None)
    if code is None:
        return None
    try:
        return int(code)
    except (TypeError, ValueError):
        return None


def _aggregate_status(results: dict[str, dict]) -> str:
    if not results:
        return "success"
    statuses = [
        str(item.get("status") or "error")
        for item in results.values()
        if str(item.get("status") or "error") != "skipped"
    ]
    if not statuses:
        return "skipped"
    if all(status == "error" for status in statuses):
        return "error"
    if any(status in {"error", "degraded"} for status in statuses):
        return "degraded"
    return "success"


def _resolve_min_interval_seconds(
    min_interval_seconds: float | int | None,
    interval_seconds: float | int | None = None,
) -> float:
    """Resolve the minimum per-source ingestion interval in seconds.

    Explicit kwargs win. Otherwise ``NEXTSTEP_INGESTION_INTERVAL_SECONDS`` (or
    the legacy ``INGESTION_INTERVAL_SECONDS`` /
    ``NEXTSTEP_INGESTION_MIN_INTERVAL_SECONDS`` aliases) configures it. Unset
    or invalid values mean "run on every invocation" (0 seconds).
    """
    selected = (
        min_interval_seconds if min_interval_seconds is not None else interval_seconds
    )
    if selected is None:
        for env_name in (
            "NEXTSTEP_INGESTION_INTERVAL_SECONDS",
            "INGESTION_INTERVAL_SECONDS",
            "NEXTSTEP_INGESTION_MIN_INTERVAL_SECONDS",
        ):
            raw = os.getenv(env_name)
            if raw is not None and str(raw).strip() != "":
                selected = raw
                break
    if selected is None:
        return 0.0
    try:
        return max(float(selected), 0.0)
    except (TypeError, ValueError):
        logger.warning("Invalid ingestion interval %r; defaulting to 0", selected)
        return 0.0


def run_sources(
    db: Session,
    config_paths=None,
    *,
    mode: str = "all",
    min_interval_seconds: float | int | None = None,
    interval_seconds: float | int | None = None,
    now: datetime | None = None,
) -> dict:
    """Run configured ingestion sources and return a per-source report.

    Each connector runs inside an isolated telemetry context. A connector
    failure rolls back its session, records an ``error`` entry with duration
    and any captured HTTP status, and lets later sources run. HTTP 4xx/5xx
    responses from a connector that otherwise completed mark that source
    ``degraded``. Overall status is ``success``, ``degraded`` (some sources
    failed/partially failed), ``skipped`` (every source was inside its minimum
    interval), or ``error`` (all attempted sources failed).

    When ``min_interval_seconds`` (or the env configuration) is greater than
    zero, a source is skipped when its ``IngestionState.last_run_at`` is newer
    than that interval; skipped sources keep their previous state untouched.
    """
    started = time.perf_counter()
    results: dict[str, dict] = {}
    total_ingested = 0
    interval = _resolve_min_interval_seconds(min_interval_seconds, interval_seconds)
    current_time = now or datetime.utcnow()

    for index, src in enumerate(_load_sources(config_paths=config_paths)):
        if not is_source_enabled(src):
            continue
        stats: dict = {}
        base_key = _source_key(src)
        source_key = base_key
        if source_key in results:
            source_key = f"{base_key}#{index + 1}"
        src_type = src.get("type")
        started_src = time.perf_counter()

        if interval > 0:
            existing_state = (
                db.query(IngestionState)
                .filter(IngestionState.source_key == source_key)
                .one_or_none()
            )
            if existing_state is not None and existing_state.last_run_at is not None:
                elapsed = (current_time - existing_state.last_run_at).total_seconds()
                if elapsed < interval:
                    results[source_key] = {
                        "source": source_key,
                        "name": str(src.get("name") or source_key),
                        "type": src_type,
                        "status": "skipped",
                        "reason": "interval_not_elapsed",
                        "inserted": 0,
                        "ingested": 0,
                        "count": 0,
                        "duration_seconds": 0.0,
                        "pages": 0,
                        "requests": 0,
                        "http_status": None,
                        "http_statuses": [],
                        "http_errors": [],
                        "error": None,
                        "interval_seconds": interval,
                        "elapsed_seconds": round(elapsed, 3),
                        "remaining_seconds": round(max(interval - elapsed, 0.0), 3),
                        "last_run_at": existing_state.last_run_at.isoformat(),
                    }
                    continue

        added = 0
        error: str | None = None
        exception_status: int | None = None

        with collect_source_telemetry() as telemetry:
            try:
                added = int(_run_source(db, src, stats) or 0)
            except Exception as exc:
                error = str(exc) or type(exc).__name__
                stats["exception"] = error[:300]
                exception_status = _exception_http_status(exc)
                logger.exception("Source ingestion failed for %s: %s", source_key, exc)
                try:
                    db.rollback()
                except Exception:
                    logger.exception(
                        "Rollback failed after source %s error", source_key
                    )

        duration_s = round(time.perf_counter() - started_src, 3)
        http_status = (
            telemetry.last_http_status
            if telemetry.last_http_status is not None
            else exception_status
        )
        if telemetry.http_errors and http_status is None:
            http_status = telemetry.http_errors[-1].get("status")

        if error is not None:
            status = "error"
        elif telemetry.all_http_failed:
            status = "error"
            error = telemetry.http_errors[-1].get("error") or "all HTTP requests failed"
        elif stats.get("attempted") and not stats.get("succeeded"):
            status = "error"
            error = "all fetches failed"
        elif telemetry.has_http_errors:
            status = "degraded"
            error = telemetry.http_errors[-1].get("error")
        elif stats.get("failed"):
            status = "degraded"
            error = "some fetches failed"
        else:
            status = "success"

        entry = {
            "source": source_key,
            "name": str(src.get("name") or source_key),
            "type": src_type,
            "status": status,
            "inserted": added,
            "ingested": added,
            "count": added,
            "duration_seconds": duration_s,
            "pages": telemetry.pages,
            "requests": telemetry.requests,
            "http_status": http_status,
            "http_statuses": list(telemetry.http_statuses),
            "http_errors": list(telemetry.http_errors),
            "error": error,
        }
        results[source_key] = entry
        total_ingested += added

        try:
            _record_state(
                db,
                source_key,
                added,
                status=status,
                meta={
                    **stats,
                    "mode": mode,
                    "status": status,
                    "inserted": added,
                    "duration_seconds": duration_s,
                    "pages": telemetry.pages,
                    "http_status": http_status,
                    "error": error,
                },
            )
        except Exception as exc:
            logger.warning(
                "Failed to record ingestion state for %s: %s", source_key, exc
            )
            try:
                db.rollback()
            except Exception:
                pass

    successful = [
        key for key, item in results.items() if item.get("status") == "success"
    ]
    degraded = [
        key for key, item in results.items() if item.get("status") == "degraded"
    ]
    failed = [key for key, item in results.items() if item.get("status") == "error"]
    skipped = [key for key, item in results.items() if item.get("status") == "skipped"]
    return {
        "status": _aggregate_status(results),
        "ingested": total_ingested,
        "total_sources": len(results),
        "successful_sources": successful,
        "degraded_sources": degraded,
        "failed_sources": failed,
        "skipped_sources": skipped,
        "min_interval_seconds": interval,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "results": results,
    }


def run_all_sources(
    db: Session,
    config_paths=None,
    *,
    detailed: bool = False,
    min_interval_seconds: float | int | None = None,
    interval_seconds: float | int | None = None,
):
    report = run_sources(
        db,
        config_paths=config_paths,
        mode="all",
        min_interval_seconds=min_interval_seconds,
        interval_seconds=interval_seconds,
    )
    if detailed:
        return report
    return int(report["ingested"])


def run_government_sources(db: Session, *, detailed: bool = False):
    report = run_sources(db, config_paths=[GOV_CONFIG_PATH], mode="government")
    if detailed:
        return report
    return int(report["ingested"])


def run_incremental_sources(
    db: Session,
    config_paths=None,
    *,
    min_interval_seconds: float | int | None = None,
    interval_seconds: float | int | None = None,
    now: datetime | None = None,
) -> dict:
    """Run incremental ingestion and return a detailed per-source report."""
    return run_sources(
        db,
        config_paths=config_paths,
        mode="incremental",
        min_interval_seconds=min_interval_seconds,
        interval_seconds=interval_seconds,
        now=now,
    )
