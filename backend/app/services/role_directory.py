"""Demand for standardized occupations across retained catalogue postings."""

from sqlalchemy import String, case, cast, distinct, func, or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    JobEntities,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleAdjacency,
    TitleNorm,
)
from .catalogue_reporting import (
    posting_history,
    retained_postings,
    timestamp,
    top_values,
)
from .management_metrics import coverage_checks, known_value


def _key(field):
    return func.lower(func.trim(field))


def _roles():
    active = JobPost.is_active.is_(True)
    named = known_value(Organization.name)
    family = case((known_value(TitleNorm.family), func.trim(TitleNorm.family)))
    entry = _key(JobPost.seniority).in_(
        ["entry", "entry level", "entry-level", "junior"]
    )
    return (
        retained_postings(
            func.min(TitleNorm.id).label("id"),
            func.min(func.trim(TitleNorm.canonical_title)).label("title"),
            func.min(family).label("family"),
            func.count(distinct(family)).label("families"),
            func.count().label("total"),
            func.count(case((active, 1))).label("active"),
            func.count(distinct(case((active & named, Organization.id)))).label(
                "employers"
            ),
            func.count(case((active & entry, 1))).label("entry"),
            func.max(JobPost.last_seen).label("last_seen"),
        )
        .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .where(known_value(TitleNorm.canonical_title))
        .group_by(_key(TitleNorm.canonical_title))
    )


def _summary(row):
    return {
        **row,
        "last_seen": timestamp(row["last_seen"]),
        "entry_percent": round(100 * row["entry"] / row["active"], 1)
        if row["active"]
        else None,
    }


def directory(db: Session, *, q, family, state, sort, limit, offset):
    groups = _roles()
    # Search across variants without discarding the other postings in a group.
    if q.strip():
        match = or_(
            TitleNorm.canonical_title.icontains(q.strip(), autoescape=True),
            JobPost.title_raw.icontains(q.strip(), autoescape=True),
        )
        groups = groups.having(func.count(case((match, 1))) > 0)
    if family.strip():
        match = TitleNorm.family.icontains(family.strip(), autoescape=True)
        groups = groups.having(func.count(case((match, 1))) > 0)
    roles = groups.subquery()
    stmt = select(roles)
    if state == "active":
        stmt = stmt.where(roles.c.active > 0)
    elif state == "historical":
        stmt = stmt.where(roles.c.active == 0)
    order = roles.c[sort].desc() if sort != "title" else _key(roles.c.title)
    page = (
        stmt.add_columns(func.count().over().label("matches"))
        .order_by(order, _key(roles.c.title), roles.c.id)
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
        "items": [_summary({key: row[key] for key in roles.c.keys()}) for row in rows],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


def _related(db, key):
    a = _key(TitleAdjacency.title_a)
    b = _key(TitleAdjacency.title_b)
    other = case((a == key, b), else_=a)
    score = func.max(TitleAdjacency.similarity)
    edges = (
        select(other.label("other"), score.label("score"))
        .where(or_(a == key, b == key), other != key)
        .group_by(other)
        .subquery()
    )
    title = _key(TitleNorm.canonical_title)
    rows = db.execute(
        retained_postings(
            func.min(TitleNorm.id), func.min(func.trim(TitleNorm.canonical_title))
        )
        .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
        .join(edges, edges.c.other == title)
        .where(known_value(TitleNorm.canonical_title))
        .group_by(title, edges.c.score)
        .order_by(edges.c.score.desc(), title)
        .limit(5)
    ).all()
    return [{"id": id_, "title": name} for id_, name in rows]


def _pay(db, scope):
    currency = case(
        (known_value(JobPost.currency), func.upper(func.trim(JobPost.currency))),
        else_="Unspecified",
    )
    rows = db.execute(
        retained_postings(currency, func.count())
        .where(scope, coverage_checks()["salary"])
        .group_by(currency)
        .order_by(func.count().desc(), currency)
    ).all()
    return [{"label": unit, "count": count} for unit, count in rows]


def profile(db: Session, title_id: int):
    title = _key(TitleNorm.canonical_title)
    key = db.execute(select(title).where(TitleNorm.id == title_id)).scalar_one_or_none()
    if key is None:
        return None
    row = db.execute(_roles().where(title == key)).mappings().one_or_none()
    if row is None:
        return None
    scope = JobPost.title_norm_id.in_(
        select(TitleNorm.id).where(title == key).correlate(None)
    )
    location = case((known_value(Location.city), Location.city), else_=Location.region)
    years = cast(JobEntities.experience["value"].as_string(), String)
    employers = db.execute(
        retained_postings(Organization.id, Organization.name, func.count())
        .join(Organization, Organization.id == JobPost.org_id)
        .where(scope, JobPost.is_active.is_(True), known_value(Organization.name))
        .group_by(Organization.id, Organization.name)
        .order_by(func.count().desc(), Organization.name, Organization.id)
        .limit(10)
    ).all()
    return {
        **_summary(row),
        "history": posting_history(db, scope),
        "employer_list": [{"id": i, "name": n, "count": c} for i, n, c in employers],
        "related": _related(db, key),
        "breakdown": {
            "advertised": top_values(db, scope, JobPost.title_raw),
            "families": top_values(
                db,
                scope,
                TitleNorm.family,
                (TitleNorm, TitleNorm.id == JobPost.title_norm_id),
            ),
            "locations": top_values(
                db, scope, location, (Location, Location.id == JobPost.location_id)
            ),
            "skills": top_values(
                db,
                scope,
                Skill.name,
                (JobSkill, JobSkill.job_post_id == JobPost.id),
                (Skill, Skill.id == JobSkill.skill_id),
            ),
            "education": top_values(db, scope, JobPost.education),
            "seniority": top_values(db, scope, JobPost.seniority),
            "years": top_values(
                db,
                scope & years.in_([str(i) for i in range(100)]),
                years,
                (JobEntities, JobEntities.job_id == JobPost.id),
            ),
            "pay": _pay(db, scope),
        },
    }
