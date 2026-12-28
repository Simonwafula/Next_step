"""Grounded profile suggestions (TODO-F02).

Suggestions are counts over active job postings seen in the last
``WINDOW_DAYS``. Nothing is invented: a figure is shown with the number of
postings behind it, and small counts are flagged ``low_confidence``. Salary
is only offered when stored postings for the role family back it.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from ..db.models import JobPost, JobSkill, Location, Skill, TitleNorm, UserProfile
from .salary_service import salary_service

WINDOW_DAYS = 60
NEW_WINDOW_DAYS = 7
MIN_SUGGESTION_COUNT = 3
MIN_SAMPLE_FOR_NOTE = 20
MAX_ITEMS = 8
CANDIDATE_POOL = 40


def _active_window(now: datetime):
    return and_(
        JobPost.is_active.is_(True),
        JobPost.first_seen >= now - timedelta(days=WINDOW_DAYS),
    )


def _item(value: str, count: int, **extra: Any) -> dict[str, Any]:
    return {
        "value": value,
        "count": count,
        "low_confidence": count < MIN_SUGGESTION_COUNT,
        **extra,
    }


def _matches_query(value: str, query: str | None) -> bool:
    return not query or query.lower() in value.lower()


def _sample_size(db: Session, now: datetime) -> int:
    return int(
        db.execute(
            select(func.count(JobPost.id)).where(_active_window(now))
        ).scalar_one()
        or 0
    )


def _role_suggestions(db: Session, now: datetime, query: str | None) -> list[dict]:
    rows = db.execute(
        select(TitleNorm.canonical_title, TitleNorm.family, func.count(JobPost.id))
        .join(JobPost, JobPost.title_norm_id == TitleNorm.id)
        .where(_active_window(now))
        .group_by(TitleNorm.canonical_title, TitleNorm.family)
        .order_by(desc(func.count(JobPost.id)))
        .limit(CANDIDATE_POOL)
    ).all()
    items = [
        _item(title, count, family=(family or "other").replace("_", " "))
        for title, family, count in rows
        if _matches_query(title, query)
    ]
    return items[:MAX_ITEMS]


def _skill_suggestions(
    db: Session,
    now: datetime,
    held: set[str],
    sample: int,
    query: str | None,
) -> list[dict]:
    rows = db.execute(
        select(Skill.name, func.count(func.distinct(JobSkill.job_post_id)))
        .join(JobSkill, JobSkill.skill_id == Skill.id)
        .join(JobPost, JobPost.id == JobSkill.job_post_id)
        .where(_active_window(now))
        .group_by(Skill.name)
        .order_by(desc(func.count(func.distinct(JobSkill.job_post_id))))
        .limit(CANDIDATE_POOL)
    ).all()
    items = []
    for name, count in rows:
        if name.lower() in held or not _matches_query(name, query):
            continue
        share = round(count / sample * 100, 1) if sample else 0.0
        items.append(_item(name, count, share_pct=share))
    return items[:MAX_ITEMS]


def _location_suggestions(
    db: Session,
    now: datetime,
    selected: set[str],
    query: str | None,
) -> list[dict]:
    place = func.coalesce(Location.region, Location.city)
    rows = db.execute(
        select(place, func.count(JobPost.id))
        .join(Location, Location.id == JobPost.location_id)
        .where(_active_window(now), place.is_not(None))
        .group_by(place)
        .order_by(desc(func.count(JobPost.id)))
        .limit(CANDIDATE_POOL)
    ).all()
    items = [
        _item(name, count, selected=name.lower() in selected)
        for name, count in rows
        if name and _matches_query(name, query)
    ]
    return items[:MAX_ITEMS]


def _opportunities(
    db: Session,
    now: datetime,
    sample: int,
    role: str | None,
    location: str | None,
) -> dict[str, Any]:
    new_count = db.execute(
        select(func.count(JobPost.id)).where(
            JobPost.is_active.is_(True),
            JobPost.first_seen >= now - timedelta(days=NEW_WINDOW_DAYS),
        )
    ).scalar_one()
    role_count = None
    role_location_count = None
    if role:
        role_filter = func.lower(JobPost.title_raw).contains(
            role.lower(), autoescape=True
        )
        role_count = int(
            db.execute(
                select(func.count(JobPost.id)).where(_active_window(now), role_filter)
            ).scalar_one()
            or 0
        )
        if location:
            role_location_count = int(
                db.execute(
                    select(func.count(JobPost.id))
                    .join(Location, Location.id == JobPost.location_id)
                    .where(
                        _active_window(now),
                        role_filter,
                        func.coalesce(Location.region, Location.city).contains(
                            location, autoescape=True
                        ),
                    )
                ).scalar_one()
                or 0
            )
    return {
        "sample_size": sample,
        "window_days": WINDOW_DAYS,
        "new_this_week": int(new_count or 0),
        "role_matches": role_count,
        "role_location_matches": role_location_count,
        "low_confidence": sample < MIN_SAMPLE_FOR_NOTE,
    }


def _salary(
    db: Session, role: str | None, experience: str | None, location: str | None
):
    if not role:
        return {
            "available": False,
            "reason": "Add a current or target role to see posted salaries.",
        }
    estimate = salary_service.estimate_salary_range(
        title=role,
        seniority=experience,
        location_text=location,
        db=db,
    )
    method = estimate.get("method")
    if method in {"heuristic", "global"} or not estimate.get("sample_size"):
        return {
            "available": False,
            "reason": "No posted salaries for this role yet.",
        }
    return {
        "available": True,
        "min": estimate["min"],
        "max": estimate["max"],
        "median": estimate["median"],
        "currency": estimate["currency"],
        "sample_size": estimate["sample_size"],
        "low_confidence": bool(estimate.get("low_confidence")),
        "method": method,
    }


def build_profile_suggestions(
    db: Session,
    profile: UserProfile | None,
    *,
    query: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return role, skill, location, opportunity and salary suggestions."""
    now = now or datetime.utcnow()
    query = (query or "").strip() or None
    held = {
        str(skill).strip().lower()
        for skill in ((profile.skills if profile else None) or {})
    }
    preferred = [
        str(loc).strip()
        for loc in ((profile.preferred_locations if profile else None) or [])
        if str(loc).strip()
    ]
    role = (profile.current_role or "").strip() if profile else ""
    experience = profile.experience_level if profile else None
    location = preferred[0] if preferred else None

    sample = _sample_size(db, now)
    notes: list[str] = []
    if sample == 0:
        notes.append(
            f"No active postings were seen in the last {WINDOW_DAYS} days, "
            "so there are no suggestions yet."
        )
    else:
        notes.append(
            f"Based on {sample} active postings seen in the last {WINDOW_DAYS} days."
        )
        if sample < MIN_SAMPLE_FOR_NOTE:
            notes.append("Few postings in this window, so treat these as indicative.")

    return {
        "window_days": WINDOW_DAYS,
        "sample_size": sample,
        "notes": notes,
        "roles": _role_suggestions(db, now, query),
        "skills": _skill_suggestions(db, now, held, sample, query),
        "locations": _location_suggestions(
            db, now, {loc.lower() for loc in preferred}, query
        ),
        "opportunities": _opportunities(db, now, sample, role or None, location),
        "salary": _salary(db, role or None, experience, location),
    }
