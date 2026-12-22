"""Read-only reporting on captured organizations and their retained postings."""

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    EmployerAccount,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleNorm,
)
from .catalogue_reporting import (
    posting_history,
    retained_postings,
    timestamp,
    top_values,
)
from .job_links import listing_url
from .management_metrics import known_value


def _companies(company_id=None):
    totals = retained_postings(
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
        "first_seen": timestamp(row["first_seen"]),
        "last_seen": timestamp(row["last_seen"]),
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
            retained_postings(JobPost.org_id)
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


def profile(db: Session, company_id: int, *, show_plan: bool):
    row = db.execute(_companies(company_id)).mappings().one_or_none()
    if row is None:
        return None
    company = _company(row)
    if show_plan and company["registered"]:
        company["plan"] = db.execute(
            select(EmployerAccount.plan).where(EmployerAccount.org_id == company_id)
        ).scalar_one_or_none()
    scope = JobPost.org_id == company_id
    company["history"] = posting_history(db, scope)
    company["breakdown"] = {
        "roles": top_values(
            db,
            scope,
            func.coalesce(
                func.nullif(func.trim(TitleNorm.canonical_title), ""), JobPost.title_raw
            ),
            (TitleNorm, TitleNorm.id == JobPost.title_norm_id),
        ),
        "locations": top_values(
            db,
            scope,
            func.coalesce(func.nullif(func.trim(Location.city), ""), Location.region),
            (Location, Location.id == JobPost.location_id),
        ),
        "skills": top_values(
            db,
            scope,
            Skill.name,
            (JobSkill, JobSkill.job_post_id == JobPost.id),
            (Skill, Skill.id == JobSkill.skill_id),
        ),
        "education": top_values(db, scope, JobPost.education),
        "sources": top_values(db, scope, JobPost.source),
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
        retained_postings(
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
                "first_seen": timestamp(row["first_seen"]),
                "last_seen": timestamp(row["last_seen"]),
            }
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
