"""Read-only reporting on captured organizations and their retained postings."""

from datetime import datetime, timezone

from sqlalchemy import case, distinct, extract, func, or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    EmployerAccount,
    JobDedupeMap,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleNorm,
)
from .job_links import listing_url
from .management_metrics import known_value, retained_post


def _timestamp(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _postings(*columns):
    return (
        select(*columns)
        .select_from(JobPost)
        .outerjoin(JobDedupeMap, JobDedupeMap.job_id == JobPost.id)
        .where(retained_post())
    )


def _companies(company_id=None):
    totals = _postings(
        JobPost.org_id,
        func.count().label("total"),
        func.count(case((JobPost.is_active.is_(True), 1))).label("active"),
        func.min(JobPost.first_seen).label("first_seen"),
        func.max(JobPost.last_seen).label("last_seen"),
    )
    if company_id is not None:
        totals = totals.where(JobPost.org_id == company_id)
    counts = totals.group_by(JobPost.org_id).subquery()
    stmt = (
        select(
            Organization.id,
            Organization.name,
            Organization.sector,
            Organization.verified,
            EmployerAccount.id.is_not(None).label("registered"),
            EmployerAccount.is_verified.label("account_verified"),
            func.coalesce(counts.c.active, 0).label("active"),
            func.coalesce(counts.c.total, 0).label("total"),
            counts.c.first_seen,
            counts.c.last_seen,
        )
        .outerjoin(counts, counts.c.org_id == Organization.id)
        .outerjoin(EmployerAccount, EmployerAccount.org_id == Organization.id)
    )
    if company_id is not None:
        stmt = stmt.where(Organization.id == company_id)
    return stmt


def _company(row):
    return {
        **row,
        "first_seen": _timestamp(row["first_seen"]),
        "last_seen": _timestamp(row["last_seen"]),
        "inactive": row["total"] - row["active"],
    }


def directory(
    db: Session, *, q, sector, location, group, verified, sort, limit, offset
):
    companies = _companies().subquery()
    c = companies.c
    stmt = select(companies)
    for column, term in ((c.name, q), (c.sector, sector)):
        if term.strip():
            stmt = stmt.where(column.icontains(term.strip(), autoescape=True))
    if location.strip():
        # Match places where the company has posted. Preserve all-time totals.
        places = (
            _postings(JobPost.org_id)
            .join(Location, Location.id == JobPost.location_id)
            .where(
                or_(
                    *(
                        field.icontains(location.strip(), autoescape=True)
                        for field in (Location.city, Location.region, Location.raw)
                    )
                )
            )
        )
        stmt = stmt.where(c.id.in_(places))
    if group == "hiring":
        stmt = stmt.where(c.active > 0, known_value(c.name))
    elif group == "registered":
        stmt = stmt.where(c.registered.is_(True))
    elif group == "captured":
        stmt = stmt.where(c.registered.is_(False))
    elif group == "no_active":
        stmt = stmt.where(c.active == 0)
    if verified is not None:
        stmt = stmt.where(c.verified.is_(verified))
    order = {
        "active": c.active.desc(),
        "total": c.total.desc(),
        "name": func.lower(c.name),
        "recent": c.last_seen.desc().nulls_last(),
    }[sort]
    page = (
        stmt.add_columns(func.count().over().label("matches"))
        .order_by(order, func.lower(c.name), c.id)
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(page).mappings().all()
    total = rows[0]["matches"] if rows else 0
    if not rows and offset:
        total = db.execute(
            select(func.count()).select_from(stmt.subquery())
        ).scalar_one()
    return {
        "items": [_company({k: row[k] for k in c.keys()}) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _history(db, company_id):
    now = datetime.now(timezone.utc)
    first = now.year * 12 + now.month - 1 - 11
    start = datetime(first // 12, first % 12 + 1, 1)
    year = extract("year", JobPost.first_seen)
    month = extract("month", JobPost.first_seen)
    rows = db.execute(
        _postings(year, month, func.count())
        .where(JobPost.org_id == company_id, JobPost.first_seen >= start)
        .group_by(year, month)
    ).all()
    counts = {(int(y), int(m)): count for y, m, count in rows}
    return [
        {"month": f"{y}-{m:02d}", "count": counts.get((y, m), 0)}
        for i in range(first, first + 12)
        for y, m in [(i // 12, i % 12 + 1)]
    ]


def _top(db, company_id, field, *joins):
    label = func.trim(field)
    volume = func.count(distinct(JobPost.id))
    stmt = _postings(label, volume)
    for table, condition in joins:
        stmt = stmt.outerjoin(table, condition)
    rows = db.execute(
        stmt.where(JobPost.org_id == company_id, known_value(label))
        .group_by(label)
        .order_by(volume.desc(), label)
        .limit(5)
    ).all()
    return [{"label": value, "count": count} for value, count in rows]


def profile(db: Session, company_id: int, *, show_plan: bool):
    row = db.execute(_companies(company_id)).mappings().one_or_none()
    if row is None:
        return None
    company = _company(row)
    if show_plan and company["registered"]:
        company["plan"] = db.execute(
            select(EmployerAccount.plan).where(EmployerAccount.org_id == company_id)
        ).scalar_one_or_none()
    company["history"] = _history(db, company_id)
    company["breakdown"] = {
        "roles": _top(
            db,
            company_id,
            func.coalesce(
                func.nullif(func.trim(TitleNorm.canonical_title), ""), JobPost.title_raw
            ),
            (TitleNorm, TitleNorm.id == JobPost.title_norm_id),
        ),
        "locations": _top(
            db,
            company_id,
            func.coalesce(func.nullif(func.trim(Location.city), ""), Location.region),
            (Location, Location.id == JobPost.location_id),
        ),
        "skills": _top(
            db,
            company_id,
            Skill.name,
            (JobSkill, JobSkill.job_post_id == JobPost.id),
            (Skill, Skill.id == JobSkill.skill_id),
        ),
        "education": _top(db, company_id, JobPost.education),
        "sources": _top(db, company_id, JobPost.source),
    }
    return company


def vacancies(db: Session, company_id: int, *, state, limit, offset):
    if (
        db.execute(
            select(Organization.id).where(Organization.id == company_id)
        ).scalar_one_or_none()
        is None
    ):
        return None
    stmt = (
        _postings(
            JobPost.id,
            JobPost.source_url,
            JobPost.url,
            JobPost.title_raw.label("title"),
            JobPost.is_active,
            JobPost.first_seen,
            JobPost.last_seen,
            JobPost.source,
            JobPost.seniority,
            JobPost.salary_min,
            JobPost.salary_max,
            JobPost.currency,
            Location.city,
            Location.region,
            TitleNorm.canonical_title,
        )
        .outerjoin(Location, Location.id == JobPost.location_id)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
        .where(JobPost.org_id == company_id)
    )
    if state != "all":
        stmt = stmt.where(JobPost.is_active.is_(state == "active"))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(JobPost.first_seen.desc(), JobPost.id.desc())
        .limit(limit)
        .offset(offset)
    ).mappings()
    return {
        "items": [
            {
                **{k: v for k, v in row.items() if k not in {"url", "source_url"}},
                "listing_url": listing_url(row["source_url"], row["url"]),
                "first_seen": _timestamp(row["first_seen"]),
                "last_seen": _timestamp(row["last_seen"]),
            }
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
