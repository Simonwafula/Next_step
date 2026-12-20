from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..db.models import ProcessingLog


def _build_payload(
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"status": status}
    if run_id:
        payload["run_id"] = run_id
    if message:
        payload["message"] = message
    if details:
        payload["details"] = details
    payload["recorded_at"] = datetime.utcnow().isoformat()
    return payload


def log_processing_event(
    db: Session,
    process_type: str,
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> ProcessingLog:
    log = ProcessingLog(
        process_type=process_type,
        results=_build_payload(status, message, details, run_id=run_id),
        processed_at=datetime.utcnow(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def update_processing_event(
    db: Session,
    log_id: int,
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> Optional[ProcessingLog]:
    log = db.get(ProcessingLog, log_id)
    if not log:
        return None
    log.results = _build_payload(status, message, details, run_id=run_id)
    log.processed_at = datetime.utcnow()
    db.commit()
    db.refresh(log)
    return log


async def log_processing_event_async(
    db: AsyncSession,
    process_type: str,
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> ProcessingLog:
    log = ProcessingLog(
        process_type=process_type,
        results=_build_payload(status, message, details, run_id=run_id),
        processed_at=datetime.utcnow(),
    )
    db.add(log)
    await _maybe_await(db.commit())
    await _maybe_await(db.refresh(log))
    return log


async def update_processing_event_async(
    db: AsyncSession,
    log_id: int,
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
) -> Optional[ProcessingLog]:
    log = await db.get(ProcessingLog, log_id)
    if not log:
        return None
    log.results = _build_payload(status, message, details, run_id=run_id)
    log.processed_at = datetime.utcnow()
    await _maybe_await(db.commit())
    await _maybe_await(db.refresh(log))
    return log


def log_monitoring_event(
    db: Session,
    status: str,
    message: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> ProcessingLog:
    return log_processing_event(
        db,
        process_type="monitoring",
        status=status,
        message=message,
        details=details,
    )


async def _maybe_await(result: Any) -> Any:
    if hasattr(result, "__await__"):
        return await result
    return result
