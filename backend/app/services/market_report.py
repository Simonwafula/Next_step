"""Demand indicators for comparable calendar windows of retained adverts."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from ..db.models import JobPost, JobSkill, Location, Organization, Skill, TitleNorm
from .catalogue_reporting import (
    day_boundary,
    label_key,
    posting_history,
    retained_postings,
)
from .management_metrics import coverage_checks, known_value
from .vacancy_inventory import market_filters


def _shift(month, delta):
    year, index = divmod(month.year * 12 + month.month - 1 + delta, 12)
    return datetime(year, index + 1, 1)


def period_end(through):
    """Return the exclusive UTC boundary, using the last complete month by default."""
    now = datetime.now(timezone.utc)
    boundary = datetime(now.year, now.month, 1)
    if not through:
        return boundary
    month = datetime.strptime(through, "%Y-%m")
    if month.year < 2 or month >= boundary or month.strftime("%Y-%m") != through:
        raise ValueError("Invalid reporting month")
    return _shift(month, 1)


def _period(db, scope, start, end):
    checks = coverage_checks()
    entry = label_key(JobPost.seniority).in_(
        ["entry", "entry level", "entry-level", "junior"]
    )
    stmt = (
        retained_postings(
            func.count().label("postings"),
            func.count(distinct(case((checks["company"], Organization.id)))).label(
                "companies"
            ),
            func.count(
                distinct(case((checks["role"], label_key(TitleNorm.canonical_title))))
            ).label("roles"),
            func.count(case((checks["salary"], 1))).label("salary"),
            func.count(case((entry, 1))).label("entry"),
            func.count(case((checks["role"], 1))).label("titled"),
            func.count(case((checks["company"], 1))).label("named"),
        )
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
        .where(
            scope,
            JobPost.first_seen >= day_boundary(start),
            JobPost.first_seen < day_boundary(end),
        )
    )
    row = db.execute(stmt).mappings().one()
    return {**row, "since": start.date(), "until": (end - timedelta(days=1)).date()}


def _ranking(db, scope, split, sort, field, *joins):
    current = JobPost.first_seen >= day_boundary(split)
    stmt = retained_postings(
        func.min(func.trim(field)).label("label"),
        func.count(distinct(case((current, JobPost.id)))).label("recent"),
        func.count(distinct(case((~current, JobPost.id)))).label("prior"),
    )
    for table, condition in joins:
        stmt = stmt.join(table, condition)
    groups = stmt.where(scope, known_value(field)).group_by(label_key(field)).subquery()
    c = groups.c
    change = c.recent - c.prior
    if sort == "volume":
        condition, order = c.recent > 0, c.recent.desc()
    elif sort == "rising":
        condition, order = change > 0, change.desc()
    else:
        condition, order = change < 0, change.asc()
    rows = (
        db.execute(
            select(groups)
            .where(condition)
            .order_by(order, c.recent.desc(), c.label)
            .limit(5)
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def report(db: Session, *, end, months, location, sector, source, sort):
    split = _shift(end, -months)
    start = _shift(split, -months)
    history_start = _shift(end, -12)
    scope = (JobPost.first_seen >= day_boundary(history_start)) & (
        JobPost.first_seen < day_boundary(end)
    )
    filters = list(market_filters(location, sector, source))
    if filters:
        # Isolate filter joins so each breakdown can use its own joins and counts.
        ids = (
            select(JobPost.id)
            .outerjoin(Organization, Organization.id == JobPost.org_id)
            .outerjoin(Location, Location.id == JobPost.location_id)
            .where(scope, *filters)
            .correlate(None)
        )
        scope = scope & JobPost.id.in_(ids)
    comparison = scope & (JobPost.first_seen >= day_boundary(start))
    place = case((known_value(Location.city), Location.city), else_=Location.region)
    dimensions = {
        "title": (
            TitleNorm.canonical_title,
            (TitleNorm, TitleNorm.id == JobPost.title_norm_id),
        ),
        "skill": (
            Skill.name,
            (JobSkill, JobSkill.job_post_id == JobPost.id),
            (Skill, Skill.id == JobSkill.skill_id),
        ),
        "education": (JobPost.education,),
        "sector": (
            Organization.sector,
            (Organization, Organization.id == JobPost.org_id),
        ),
        "location": (place, (Location, Location.id == JobPost.location_id)),
        "source": (JobPost.source,),
    }
    last = _shift(end, -1)
    return {
        "through": last.strftime("%Y-%m"),
        "months": months,
        "recent": _period(db, scope, split, end),
        "prior": _period(db, scope, start, split),
        "history": posting_history(db, scope, through=last),
        "rankings": {
            key: _ranking(db, comparison, split, sort, *fields)
            for key, fields in dimensions.items()
        },
    }
