"""Shared metrics over retained postings for management directories."""

from datetime import datetime, timezone

from sqlalchemy import Date, distinct, extract, func, literal, select

from ..db.models import JobDedupeMap, JobPost, JobSkill, Skill
from .management_metrics import known_value, retained_post


def timestamp(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def retained_postings(*columns):
    return (
        select(*columns)
        .select_from(JobPost)
        .outerjoin(JobDedupeMap, JobDedupeMap.job_id == JobPost.id)
        .where(retained_post())
    )


def day_boundary(value):
    # SQLite may store midnight with or without fractional seconds. Bind a DATE
    # so either timestamp representation falls on the correct side of the limit.
    day = value.date() if isinstance(value, datetime) else value
    return literal(day, type_=Date())


def posting_history(db, scope, *, through=None):
    now = through or datetime.now(timezone.utc)
    first = now.year * 12 + now.month - 1 - 11
    start = datetime(first // 12, first % 12 + 1, 1)
    year = extract("year", JobPost.first_seen)
    month = extract("month", JobPost.first_seen)
    rows = db.execute(
        retained_postings(year, month, func.count())
        .where(scope, JobPost.first_seen >= day_boundary(start))
        .group_by(year, month)
    ).all()
    counts = {(int(y), int(m)): count for y, m, count in rows}
    return [
        {"month": f"{y}-{m:02d}", "count": counts.get((y, m), 0)}
        for i in range(first, first + 12)
        for y, m in [(i // 12, i % 12 + 1)]
    ]


def top_values(db, scope, field, *joins):
    label = func.trim(field)
    volume = func.count(distinct(JobPost.id))
    stmt = retained_postings(label, volume)
    for table, condition in joins:
        stmt = stmt.outerjoin(table, condition)
    rows = db.execute(
        stmt.where(scope, known_value(label))
        .group_by(label)
        .order_by(volume.desc(), label)
        .limit(5)
    ).all()
    return [{"label": value, "count": count} for value, count in rows]


def label_key(field):
    return func.lower(func.trim(field))


def requirement_scope(kind, name):
    value = func.lower(name.strip())
    if kind == "education":
        return known_value(JobPost.education) & (label_key(JobPost.education) == value)
    jobs = (
        select(JobSkill.job_post_id)
        .join(Skill, Skill.id == JobSkill.skill_id)
        .where(known_value(Skill.name), label_key(Skill.name) == value)
        .correlate(None)
    )
    return JobPost.id.in_(jobs)
