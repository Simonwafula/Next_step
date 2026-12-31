"""Job-alert matching and delivery (TODO-F03).

The matcher runs from the CLI/systemd timer as well as the legacy Celery task.
Each matching active job is delivered at most once per alert: a unique
``JobAlertDelivery`` row records every job included in a notification or email.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Callable, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..db.database import SessionLocal
from ..db.models import (
    JobAlert,
    JobAlertDelivery,
    User,
    UserNotification,
)
from .email_service import is_email_configured, send_email
from .job_alert_tokens import create_unsubscribe_token

logger = logging.getLogger(__name__)

FREQUENCY_WINDOWS: dict[str, timedelta] = {
    "immediate": timedelta(hours=1),
    "daily": timedelta(hours=24),
    "weekly": timedelta(hours=168),
}
ALERT_FREQUENCIES: tuple[str, ...] = tuple(FREQUENCY_WINDOWS)
ALLOWED_FILTER_KEYS: tuple[str, ...] = (
    "location",
    "seniority",
    "title",
    "company",
    "role_family",
    "county",
    "sector",
)
ALLOWED_DELIVERY_METHODS: tuple[str, ...] = ("email", "whatsapp")
# WhatsApp remains out of scope until credentials and budget are approved, so
# alert creation accepts email only. Legacy rows with "whatsapp" are reported
# honestly at delivery time instead of failing the whole alert.
ALERT_API_DELIVERY_METHODS: tuple[str, ...] = ("email",)
SEARCH_PAGE_SIZE = 20
MAX_ALERT_SEARCH_PAGES = 10
PREVIEW_RESULT_LIMIT = 5


def normalize_frequency(value: str | None) -> str:
    """Return a supported alert frequency or raise ValueError."""
    frequency = (value or "").strip().lower()
    if frequency not in FREQUENCY_WINDOWS:
        allowed = ", ".join(ALERT_FREQUENCIES)
        raise ValueError(f"frequency must be one of: {allowed}")
    return frequency


def normalize_delivery_methods(
    methods: Iterable[str] | None,
    *,
    allowed: Iterable[str] = ALLOWED_DELIVERY_METHODS,
) -> list[str]:
    """Validate and dedupe alert delivery methods (in-app is always created)."""
    allowed_values = tuple(allowed)
    normalized: list[str] = []
    for method in methods or []:
        value = str(method).strip().lower()
        if not value:
            continue
        if value not in allowed_values:
            allowed_text = ", ".join(allowed_values)
            raise ValueError(f"delivery_methods must be drawn from: {allowed_text}")
        if value not in normalized:
            normalized.append(value)
    return normalized


def is_whatsapp_configured() -> bool:
    """Return True when Twilio WhatsApp outbound credentials are present."""
    return bool(
        settings.TWILIO_ACCOUNT_SID
        and settings.TWILIO_AUTH_TOKEN
        and settings.TWILIO_WHATSAPP_FROM
    )


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def _parse_first_seen(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return _naive_utc(value)
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return _naive_utc(datetime.fromisoformat(text))
    except ValueError:
        return None


def _job_id(job: dict[str, Any]) -> int | None:
    try:
        job_id = int(job.get("id"))
    except (TypeError, ValueError):
        return None
    return job_id if job_id > 0 else None


def build_alert_refinements(filters: dict[str, Any] | None) -> dict[str, str]:
    """Keep saved-search semantics without forwarding arbitrary filter keys."""
    filters = filters if isinstance(filters, dict) else {}
    return {
        key: filters[key]
        for key in ALLOWED_FILTER_KEYS
        if isinstance(filters.get(key), str) and filters[key].strip()
    }


def _extract_search_jobs(response: Any) -> list[dict[str, Any]]:
    if isinstance(response, dict):
        jobs = response.get("jobs") or response.get("results") or []
    else:
        jobs = response or []
    return [job for job in jobs if isinstance(job, dict)]


def match_alert_jobs(
    db: Session,
    *,
    query: str,
    filters: dict[str, Any] | None = None,
    since: datetime | None = None,
    exclude_delivered: bool = True,
    alert_id: int | None = None,
    max_matches: int = 100,
) -> list[dict[str, Any]]:
    """Shared matching rules for alert delivery and preview (TODO-F04).

    Both callers go through this function so preview counts and top results
    reflect exactly the search, filter sanitisation, paging, recency window
    and delivered-ledger rules used when an alert is delivered.
    """
    from .search import search_jobs

    filters = filters if isinstance(filters, dict) else {}
    refinements = build_alert_refinements(filters)
    high_confidence_only = filters.get("high_confidence_only") is True

    delivered_ids: set[int] = set()
    if exclude_delivered and alert_id is not None:
        delivered_ids = set(
            db.execute(
                select(JobAlertDelivery.job_post_id).where(
                    JobAlertDelivery.alert_id == alert_id
                )
            )
            .scalars()
            .all()
        )

    cutoff = _naive_utc(since) if since is not None else None
    matched: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    raw_seen_ids: set[int] = set()
    offset = 0

    for page_index in range(MAX_ALERT_SEARCH_PAGES):
        kwargs: dict[str, Any] = {
            "q": query,
            "high_confidence_only": high_confidence_only,
            **refinements,
        }
        if offset:
            kwargs["limit"] = SEARCH_PAGE_SIZE
            kwargs["offset"] = offset
        page = _extract_search_jobs(search_jobs(db, **kwargs))
        new_raw_ids = [
            jid
            for job in page
            if (jid := _job_id(job)) is not None and jid not in raw_seen_ids
        ]
        for job in page:
            job_id = _job_id(job)
            if job_id is None:
                continue
            raw_seen_ids.add(job_id)
            if job_id in seen_ids or job_id in delivered_ids:
                continue
            if cutoff is not None:
                first_seen = _parse_first_seen(job.get("first_seen"))
                if first_seen is None or first_seen <= cutoff:
                    continue
            seen_ids.add(job_id)
            matched.append(job)
            if len(matched) >= max_matches:
                return matched

        # The default search page is 20 items. A shorter page is the end.
        if len(page) < SEARCH_PAGE_SIZE:
            break
        # Protect against test doubles or stale pages returning the same rows.
        if not new_raw_ids:
            break
        if page_index + 1 >= MAX_ALERT_SEARCH_PAGES:
            break
        offset += SEARCH_PAGE_SIZE

    return matched


def matching_alert_jobs(
    db: Session,
    alert: JobAlert,
    *,
    since: datetime | None = None,
    exclude_delivered: bool = True,
    max_matches: int = 100,
) -> list[dict[str, Any]]:
    """Return matching search jobs for a saved alert using shared rules."""
    return match_alert_jobs(
        db,
        query=alert.query,
        filters=alert.filters if isinstance(alert.filters, dict) else {},
        since=since,
        exclude_delivered=exclude_delivered,
        alert_id=alert.id,
        max_matches=max_matches,
    )


def _describe_filters(filters: dict[str, Any]) -> str:
    refinements = build_alert_refinements(filters)
    parts = [f"{key}: {value}" for key, value in refinements.items()]
    if filters.get("high_confidence_only") is True:
        parts.append("high confidence only")
    return ", ".join(parts)


def preview_alert_matches(
    db: Session,
    *,
    query: str,
    filters: dict[str, Any] | None = None,
    frequency: str = "daily",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Preview matching jobs for unsaved alert criteria without writing rows.

    The recency window and read-only search match the first delivery for an
    alert with this frequency. When nothing matches, the response explains
    whether the search is empty, only has older postings outside the window,
    or is narrowed by the high-confidence filter.
    """
    normalized_frequency = normalize_frequency(frequency)
    filters = filters if isinstance(filters, dict) else {}
    run_time = _naive_utc(now or datetime.utcnow())
    window = FREQUENCY_WINDOWS[normalized_frequency]
    window_hours = int(window.total_seconds() // 3600)
    cutoff = run_time - window

    matches = match_alert_jobs(
        db,
        query=query,
        filters=filters,
        since=cutoff,
        exclude_delivered=False,
        max_matches=100,
    )
    count = len(matches)
    is_capped = count >= 100

    reason: str | None = None
    total_matches = count
    if count:
        noun = "job" if count == 1 else "jobs"
        message = (
            f"{count} matching {noun} first seen in the last {window_hours} hours."
        )
        if is_capped:
            message = (
                f"At least {count} matching jobs were first seen in the last "
                f"{window_hours} hours."
            )
    else:
        all_matches = match_alert_jobs(
            db,
            query=query,
            filters=filters,
            since=None,
            exclude_delivered=False,
            max_matches=100,
        )
        total_matches = len(all_matches)
        all_capped = total_matches >= 100
        if total_matches:
            reason = "outside_window"
            noun = "job" if total_matches == 1 else "jobs"
            at_least = "At least " if all_capped else ""
            message = (
                f"{at_least}{total_matches} matching {noun} found, but none were "
                f"first seen in the last {window_hours} hours. Choose a wider "
                "frequency or wait for new postings."
            )
        elif filters.get("high_confidence_only") is True:
            unfiltered = dict(filters)
            unfiltered.pop("high_confidence_only", None)
            confidence_matches = match_alert_jobs(
                db,
                query=query,
                filters=unfiltered,
                since=cutoff,
                exclude_delivered=False,
                max_matches=100,
            )
            if confidence_matches:
                reason = "high_confidence_only"
                found = len(confidence_matches)
                total_matches = found
                noun = "job" if found == 1 else "jobs"
                at_least = "At least " if found >= 100 else ""
                message = (
                    f"{at_least}{found} matching {noun} excluded because "
                    '"High confidence only" is on. Turn it off to include them.'
                )
            else:
                reason = "no_matches"
                message = (
                    f'No active jobs match "{query}" with the current filters '
                    f"({_describe_filters(filters)}). Try broader keywords or "
                    "remove a filter."
                )
        else:
            reason = "no_matches"
            filter_text = _describe_filters(filters)
            if filter_text:
                message = (
                    f'No active jobs match "{query}" with the current filters '
                    f"({filter_text}). Try broader keywords or remove a filter."
                )
            else:
                message = (
                    f'No active jobs match "{query}". Try broader or different '
                    "keywords."
                )

    return {
        "count": count,
        "total_matches": total_matches,
        "is_capped": is_capped,
        "frequency": normalized_frequency,
        "window_hours": window_hours,
        "high_confidence_only": filters.get("high_confidence_only") is True,
        "filters_applied": build_alert_refinements(filters),
        "results": matches[:PREVIEW_RESULT_LIMIT],
        "reason": reason,
        "message": message,
        "previewed_at": run_time.isoformat(),
    }


def _format_job_alert_message(jobs: list[dict[str, Any]], alert_name: str) -> str:
    if not jobs:
        return f"No new jobs found for '{alert_name}'"
    lines = [f"New opportunities matching your '{alert_name}' alert:", ""]
    for index, job in enumerate(jobs[:5], 1):
        title = job.get("title") or "Unknown role"
        company = job.get("organization") or job.get("company") or "Unknown company"
        location = job.get("location") or ""
        line = f"{index}. {title} — {company}"
        if location:
            line += f" ({location})"
        lines.append(line)
    if len(jobs) > 5:
        lines.append(f"...and {len(jobs) - 5} more opportunities.")
    return "\n".join(lines)


def build_unsubscribe_url(alert_id: int, user_id: int) -> str:
    token = create_unsubscribe_token(alert_id, user_id)
    base = settings.WEBSITE_URL.rstrip("/")
    return f"{base}/api/users/job-alerts/unsubscribe?token={token}"


def _build_job_alert_email(
    alert: JobAlert,
    jobs: list[dict[str, Any]],
    unsubscribe_url: str,
) -> tuple[str, str]:
    count = len(jobs)
    noun = "job" if count == 1 else "jobs"
    name = " ".join(alert.name.split())
    subject = f"{count} new {noun} match your '{name}' alert"
    lines = [
        "Hi there,",
        "",
        f"We found {count} new {noun} matching your '{alert.name}' job alert.",
        "",
        "Here are the top matches:",
        "",
    ]
    for index, job in enumerate(jobs[:10], 1):
        title = job.get("title") or "Unknown role"
        company = job.get("organization") or job.get("company") or "Unknown company"
        location = job.get("location") or ""
        link = job.get("application_url") or job.get("url") or ""
        lines.append(f"{index}. {title}")
        lines.append(f"   Company: {company}")
        if location:
            lines.append(f"   Location: {location}")
        if link:
            lines.append(f"   Link: {link}")
        lines.append("")
    if count > 10:
        lines.append(f"...and {count - 10} more matching jobs on NextStep.")
        lines.append("")
    lines.extend(
        [
            "---",
            "You are receiving this email because you set up a job alert on NextStep.",
            f"Pause this alert: {unsubscribe_url}",
            f"Manage all alerts: {settings.WEBSITE_URL.rstrip('/')}/index.html#alerts",
        ]
    )
    return subject, "\n".join(lines)


def _format_whatsapp_message(jobs: list[dict[str, Any]], alert_name: str) -> str:
    lines = [f"{len(jobs)} new jobs for '{alert_name}':", ""]
    for index, job in enumerate(jobs[:5], 1):
        title = job.get("title") or "Unknown role"
        company = job.get("organization") or job.get("company") or "Unknown company"
        location = job.get("location") or ""
        suffix = f" | {location}" if location else ""
        lines.append(f"{index}. {title} — {company}{suffix}")
    return "\n".join(lines)


def _send_alert_email(
    sender: Callable[[str, str, str], bool],
    to_address: str,
    subject: str,
    body: str,
) -> bool:
    try:
        return bool(sender(to_address, subject, body))
    except Exception as exc:  # pragma: no cover - defensive logging path
        logger.error("Job alert email failed: %s", type(exc).__name__)
        return False


def _send_alert_whatsapp(
    sender: Callable[..., Any],
    to_number: str,
    message: str,
) -> bool:
    try:
        result = sender(to_number, message)
        if inspect.isawaitable(result):
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                result = asyncio.run(result)
            else:
                result.close()
                raise RuntimeError("WhatsApp sender called inside an event loop")
        return bool(result)
    except Exception as exc:
        logger.error("Job alert WhatsApp delivery failed: %s", exc)
        return False


def _deliver_alert(
    db: Session,
    alert: JobAlert,
    jobs: list[dict[str, Any]],
    *,
    now: datetime,
    frequency: str,
    email_sender: Callable[[str, str, str], bool] | None,
    email_ready: bool,
    whatsapp_sender: Callable[..., Any] | None,
    counters: dict[str, int],
) -> None:
    user = db.execute(select(User).where(User.id == alert.user_id)).scalar_one_or_none()
    if user is None or not user.is_active:
        return

    count = len(jobs)
    noun = "job" if count == 1 else "jobs"
    delivered_via = ["in_app"]
    delivery_status: dict[str, str] = {"in_app": "sent"}

    notification = UserNotification(
        user_id=user.id,
        type="job_alert",
        title=f"{count} new {noun} match '{alert.name}'"[:255],
        message=_format_job_alert_message(jobs, alert.name),
        data={
            "alert_id": alert.id,
            "frequency": frequency,
            "job_count": count,
            "job_ids": [jid for job in jobs[:10] if (jid := _job_id(job))],
        },
        # Separate copies from the mutated locals so SQLAlchemy detects the
        # final delivery status on assignment.
        delivered_via=["in_app"],
        delivery_status={"in_app": "sent"},
    )
    db.add(notification)
    db.flush()

    for job in jobs:
        job_id = _job_id(job)
        if job_id is None:
            continue
        db.add(
            JobAlertDelivery(
                alert_id=alert.id,
                job_post_id=job_id,
                notification_id=notification.id,
                frequency=frequency,
                notified_at=now,
            )
        )

    alert.last_triggered = now
    alert.last_jobs_count = count
    alert.jobs_found_total = (alert.jobs_found_total or 0) + count
    db.add(alert)
    # Commit the unique alert/job claims and in-app notification together
    # before sending. SMTP has no transactional rollback or idempotency key.
    methods = (
        normalize_delivery_methods(alert.delivery_methods or [])
        if alert.delivery_opted_in_at
        else []
    )
    notification.delivery_status = {
        **delivery_status,
        **{method: "unknown" for method in methods},
    }
    db.commit()
    counters["notifications_created"] += 1
    counters["jobs_alerted"] += count

    if not methods:
        return
    # A pause, opt-out or deletion while matching must suppress outbound sends.
    current = db.scalar(
        select(JobAlert)
        .where(JobAlert.id == alert.id)
        .execution_options(populate_existing=True)
    )
    if (
        not current
        or not current.is_active
        or not current.delivery_opted_in_at
        or not user.is_active
    ):
        return
    methods = [method for method in methods if method in current.delivery_methods]
    if "email" in methods:
        if not user.is_verified:
            delivery_status["email"] = "unverified"
        elif not user.email:
            delivery_status["email"] = "no_recipient"
            counters["emails_skipped_no_recipient"] += 1
        elif not email_ready:
            delivery_status["email"] = "not_configured"
            counters["emails_skipped_not_configured"] += 1
        else:
            sender = email_sender or send_email
            unsubscribe_url = build_unsubscribe_url(alert.id, alert.user_id)
            subject, body = _build_job_alert_email(alert, jobs, unsubscribe_url)
            if _send_alert_email(sender, user.email, subject, body):
                delivered_via.append("email")
                delivery_status["email"] = "sent"
                counters["emails_sent"] += 1
            else:
                delivery_status["email"] = "failed"
                counters["emails_failed"] += 1

    if "whatsapp" in methods:
        number = user.whatsapp_number or user.phone
        if not number:
            delivery_status["whatsapp"] = "no_recipient"
            counters["whatsapp_skipped_no_recipient"] += 1
        elif whatsapp_sender is None and not is_whatsapp_configured():
            delivery_status["whatsapp"] = "not_configured"
            counters["whatsapp_skipped_not_configured"] += 1
        else:
            sender = whatsapp_sender
            if sender is None:
                from ..webhooks.whatsapp import send_whatsapp_message as sender
            message = _format_whatsapp_message(jobs, alert.name)
            if _send_alert_whatsapp(sender, number, message):
                delivered_via.append("whatsapp")
                delivery_status["whatsapp"] = "sent"
                counters["whatsapp_sent"] += 1
            else:
                delivery_status["whatsapp"] = "failed"
                counters["whatsapp_failed"] += 1

    # Assign fresh copies so SQLAlchemy persists the mutable JSON updates.
    notification.delivered_via = list(delivered_via)
    notification.delivery_status = dict(delivery_status)


def process_job_alerts(
    frequency: str | None = None,
    *,
    db: Session | None = None,
    now: datetime | None = None,
    session_factory: Callable[[], Session] | None = None,
    email_sender: Callable[[str, str, str], bool] | None = None,
    email_enabled: bool | None = None,
    whatsapp_sender: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Match and deliver active job alerts, skipping jobs already delivered.

    ``frequency`` limits the run to one alert frequency; when omitted all active
    alerts are considered. An alert is not delivered again until its frequency
    window has elapsed since its last delivery, and each matched job is recorded
    so reruns never create a second notification or email for that alert/job.
    """
    requested_frequency = normalize_frequency(frequency) if frequency else None
    run_time = _naive_utc(now or datetime.utcnow())
    owns_session = db is None
    session = db or (session_factory or SessionLocal)()
    counters: dict[str, int] = {
        "alerts_considered": 0,
        "alerts_processed": 0,
        "alerts_with_matches": 0,
        "alerts_skipped_not_due": 0,
        "alerts_skipped_unknown_frequency": 0,
        "alerts_failed": 0,
        "notifications_created": 0,
        "jobs_alerted": 0,
        "emails_sent": 0,
        "emails_failed": 0,
        "emails_skipped_not_configured": 0,
        "emails_skipped_no_recipient": 0,
        "whatsapp_sent": 0,
        "whatsapp_failed": 0,
        "whatsapp_skipped_not_configured": 0,
        "whatsapp_skipped_no_recipient": 0,
    }
    if email_enabled is None:
        email_ready = True if email_sender is not None else is_email_configured()
    else:
        email_ready = bool(email_enabled)
    sender = email_sender or send_email

    try:
        alerts = (
            session.execute(
                select(JobAlert.id)
                .where(JobAlert.is_active.is_(True))
                .order_by(JobAlert.id.asc())
            )
            .scalars()
            .all()
        )
        counters["alerts_considered"] = len(alerts)
        for alert_id in alerts:
            # Serialize runners on PostgreSQL and recheck eligibility after waiting.
            alert = session.scalar(
                select(JobAlert)
                .where(JobAlert.id == alert_id, JobAlert.is_active.is_(True))
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if alert is None:
                session.rollback()
                continue
            try:
                alert_frequency = normalize_frequency(alert.frequency)
            except ValueError:
                session.rollback()
                counters["alerts_skipped_unknown_frequency"] += 1
                continue
            if requested_frequency and alert_frequency != requested_frequency:
                session.rollback()
                continue

            window = FREQUENCY_WINDOWS[alert_frequency]
            if alert.last_triggered is not None:
                last_triggered = _naive_utc(alert.last_triggered)
                if run_time - last_triggered < window:
                    session.rollback()
                    counters["alerts_skipped_not_due"] += 1
                    continue
                since = last_triggered
            else:
                since = run_time - window

            counters["alerts_processed"] += 1
            try:
                jobs = matching_alert_jobs(
                    session,
                    alert,
                    since=since,
                    exclude_delivered=True,
                )
                if not jobs:
                    session.rollback()
                    continue
                counters["alerts_with_matches"] += 1
                _deliver_alert(
                    session,
                    alert,
                    jobs,
                    now=run_time,
                    frequency=alert_frequency,
                    email_sender=sender,
                    email_ready=email_ready,
                    whatsapp_sender=whatsapp_sender,
                    counters=counters,
                )
                session.commit()
            except Exception as exc:
                session.rollback()
                counters["alerts_failed"] += 1
                logger.error(
                    "Error processing alert %s: %s", alert_id, type(exc).__name__
                )
                continue

        counters.update(
            {
                "status": "completed",
                "frequency": requested_frequency or "all",
                "notifications_sent": counters["notifications_created"],
                "processed_at": run_time.isoformat(),
            }
        )
        return counters
    finally:
        if owns_session:
            session.close()
