"""Distinct posting demand for linked skills and recorded education."""

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from ..db.models import JobPost, JobSkill, Location, Organization, Skill, TitleNorm
from .catalogue_reporting import (
    label_key,
    posting_history,
    requirement_scope,
    retained_postings,
    top_values,
)
from .management_metrics import known_value


def _demand(kind):
    field = Skill.name if kind == "skill" else JobPost.education
    active = JobPost.is_active.is_(True)
    named = known_value(Organization.name)
    role = known_value(TitleNorm.canonical_title)
    stmt = (
        retained_postings(
            func.min(func.trim(field)).label("name"),
            func.count(distinct(JobPost.id)).label("total"),
            func.count(distinct(case((active, JobPost.id)))).label("active"),
            func.count(distinct(case((active & named, Organization.id)))).label(
                "employers"
            ),
            func.count(
                distinct(case((active & role, label_key(TitleNorm.canonical_title))))
            ).label("roles"),
        )
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
    )
    if kind == "skill":
        stmt = stmt.join(JobSkill, JobSkill.job_post_id == JobPost.id).join(
            Skill, Skill.id == JobSkill.skill_id
        )
    return stmt.where(known_value(field)).group_by(label_key(field))


def directory(db: Session, *, kind, q, state, sort, limit, offset):
    groups = _demand(kind).subquery()
    c = groups.c
    stmt = select(groups)
    if q.strip():
        stmt = stmt.where(c.name.icontains(q.strip(), autoescape=True))
    if state == "active":
        stmt = stmt.where(c.active > 0)
    elif state == "historical":
        stmt = stmt.where(c.active == 0)
    order = c[sort].desc() if sort != "name" else label_key(c.name)
    page = (
        stmt.add_columns(func.count().over().label("matches"))
        .order_by(order, label_key(c.name))
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(page).mappings().all()
    total = rows[0]["matches"] if rows else 0
    if offset and not rows:
        total = db.execute(
            select(func.count()).select_from(stmt.subquery())
        ).scalar_one()
    return {
        "items": [{key: row[key] for key in c.keys()} for row in rows],
        "kind": kind,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _rank(db, scope, field, *joins):
    volume = func.count(distinct(JobPost.id))
    stmt = retained_postings(func.min(func.trim(field)), volume)
    for table, condition in joins:
        stmt = stmt.join(table, condition)
    rows = db.execute(
        stmt.where(scope, known_value(field))
        .group_by(label_key(field))
        .order_by(volume.desc(), label_key(field))
        .limit(5)
    ).all()
    return [{"label": label, "count": count} for label, count in rows]


def profile(db: Session, *, kind, name):
    field = Skill.name if kind == "skill" else JobPost.education
    row = (
        db.execute(_demand(kind).where(label_key(field) == func.lower(name.strip())))
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    scope = requirement_scope(kind, name)
    active = scope & JobPost.is_active.is_(True)
    related = active
    if kind == "skill":
        related = active & (label_key(Skill.name) != func.lower(name.strip()))
    location = case((known_value(Location.city), Location.city), else_=Location.region)
    employers = db.execute(
        retained_postings(Organization.id, Organization.name, func.count())
        .join(Organization, Organization.id == JobPost.org_id)
        .where(active, known_value(Organization.name))
        .group_by(Organization.id, Organization.name)
        .order_by(func.count().desc(), Organization.name, Organization.id)
        .limit(5)
    ).all()
    groups = {
        "roles": _rank(
            db,
            active,
            TitleNorm.canonical_title,
            (TitleNorm, TitleNorm.id == JobPost.title_norm_id),
        ),
        "employers": [
            {"id": i, "label": n, "count": count} for i, n, count in employers
        ],
        "skills": _rank(
            db,
            related,
            Skill.name,
            (JobSkill, JobSkill.job_post_id == JobPost.id),
            (Skill, Skill.id == JobSkill.skill_id),
        ),
        "locations": top_values(
            db, active, location, (Location, Location.id == JobPost.location_id)
        ),
        "seniority": top_values(db, active, JobPost.seniority),
    }
    if kind == "skill":
        groups["education"] = _rank(db, active, JobPost.education)
    return {
        **row,
        "kind": kind,
        "history": posting_history(db, scope),
        "breakdown": groups,
    }
