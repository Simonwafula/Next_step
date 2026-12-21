from datetime import datetime
import os
import yaml

from sqlalchemy.orm import Session

from .connectors.greenhouse import ingest_greenhouse
from .connectors.lever import ingest_lever
from .connectors.rss import ingest_rss
from .connectors.html_generic import ingest_html_generic
from .connectors.gov_careers import ingest_gov_careers
from .connectors.tender_rss import ingest_tender_rss
from .connectors.telegram import ingest_telegram
from ..db.models import IngestionState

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
        # Preserve connector-owned keys (Telegram uses meta_json for backfill
        # cursors) and keep the latest runner stats alongside them.
        merged = dict(state.meta_json or {})
        merged["last_run"] = meta
        state.meta_json = merged
    db.commit()


def _run_source(db: Session, src: dict, stats: dict | None = None) -> int:
    kwargs = dict(src)
    if stats is not None:
        kwargs["_stats"] = stats
    stype = src.get("type")
    if stype == "greenhouse":
        return ingest_greenhouse(db, **kwargs)
    if stype == "lever":
        return ingest_lever(db, **kwargs)
    if stype == "rss":
        return ingest_rss(db, **kwargs)
    if stype == "html_generic":
        return ingest_html_generic(db, **kwargs)
    if stype == "gov_careers":
        return ingest_gov_careers(db, **kwargs)
    if stype == "tender_rss":
        return ingest_tender_rss(db, **kwargs)
    if stype == "telegram":
        return ingest_telegram(db, **kwargs)
    return 0


def _final_status(
    base_status: str, stats: dict, *, failed_with_exception: bool = False
):
    if failed_with_exception:
        return "error"
    attempted = int(stats.get("attempted") or 0)
    failed = int(stats.get("failed") or 0)
    succeeded = int(stats.get("succeeded") or 0)
    if failed and succeeded == 0:
        return "error"
    if failed:
        return "degraded"
    if attempted and succeeded == 0:
        return "error"
    return base_status


def _run_configured_sources(db: Session, base_status: str, config_paths=None) -> int:
    count = 0
    for src in _load_sources(config_paths=config_paths):
        if not is_source_enabled(src):
            continue
        source_key = _source_key(src)
        stats: dict = {}
        try:
            added = _run_source(db, src, stats)
            count += added
            status = _final_status(base_status, stats)
            _record_state(db, source_key, added, status=status, meta=stats)
        except Exception as e:
            try:
                db.rollback()
            except Exception:
                pass
            error_meta = dict(stats)
            error_meta["exception"] = str(e)[:300]
            _record_state(db, source_key, 0, status="error", meta=error_meta)
            print(f"[INGEST ERROR] {src}: {e}")
    return count


def run_all_sources(db: Session, config_paths=None) -> int:
    return _run_configured_sources(db, "success", config_paths=config_paths)


def run_government_sources(db: Session) -> int:
    return run_all_sources(db, config_paths=[GOV_CONFIG_PATH])


def run_incremental_sources(db: Session, config_paths=None) -> int:
    return _run_configured_sources(db, "incremental", config_paths=config_paths)
