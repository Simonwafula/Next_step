"""Read-only inventory, including orphan records and the duplicate review queue."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    JobDedupeMap,
    JobEntities,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleNorm,
)
from .catalogue_reporting import requirement_scope, timestamp
from .job_links import destination, listing_url
from .management_metrics import coverage_checks, retained_post


def _inventory(*extra):
    return (
        select(
            JobPost.id,
            JobPost.title_raw.label("title"),
            JobPost.source,
            JobPost.is_active,
            JobPost.first_seen,
            JobPost.last_seen,
            JobPost.seniority,
            JobPost.salary_min,
            JobPost.salary_max,
            JobPost.currency,
            Organization.name.label("company"),
            Organization.id.label("company_id"),
            Organization.sector,
            TitleNorm.canonical_title,
            Location.city,
            Location.region,
            Location.raw.label("location_raw"),
            JobDedupeMap.status,
            JobDedupeMap.canonical_job_id,
            *(check.label("has_" + key) for key, check in coverage_checks().items()),
            *extra,
        )
        .select_from(JobPost)
        .outerjoin(JobDedupeMap, JobDedupeMap.job_id == JobPost.id)
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .outerjoin(Location, Location.id == JobPost.location_id)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
    )


def _record(row):
    job = dict(row)
    job["missing"] = [
        key[4:] for key in row.keys() if key.startswith("has_") and not job[key]
    ]
    status = job.pop("status")
    if job["canonical_job_id"] == job["id"]:
        job["canonical_job_id"] = None
    job["duplicate"] = status if job["canonical_job_id"] else None
    for key in ("first_seen", "last_seen"):
        job[key] = timestamp(job[key])
    return {k: v for k, v in job.items() if not k.startswith("has_")}


def _contains(value, *fields):
    return or_(*(field.icontains(value.strip(), autoescape=True) for field in fields))


def market_filters(location, sector, source):
    for word, fields in (
        (location, (Location.city, Location.region, Location.raw)),
        (sector, (Organization.sector,)),
        (source, (JobPost.source,)),
    ):
        if word.strip():
            yield _contains(word, *fields)


def search(
    db: Session,
    *,
    q,
    state,
    missing,
    location,
    sector,
    source,
    seniority,
    years,
    currency,
    paid,
    since,
    until,
    title,
    limit,
    offset,
    skill="",
    also_skill="",
    education="",
):
    stmt = _inventory()
    if state in ("merged", "pending"):
        stmt = stmt.where(
            JobDedupeMap.canonical_job_id != JobPost.id, JobDedupeMap.status == state
        )
    elif state != "indexed":
        stmt = stmt.where(retained_post())
        if state != "retained":
            stmt = stmt.where(JobPost.is_active.is_(state == "active"))

    checks = coverage_checks()
    if missing == "unlinked":
        stmt = stmt.where(Organization.id.is_(None))
    elif missing == "any":
        stmt = stmt.where(~and_(*checks.values()))
    elif missing:
        stmt = stmt.where(~checks[missing])
    if paid is not None:
        stmt = stmt.where(checks["salary"] if paid else ~checks["salary"])
    if currency.strip():
        stmt = stmt.where(
            checks["salary"],
            func.upper(func.trim(JobPost.currency)) == currency.strip().upper(),
        )
    if title.strip():
        stmt = stmt.where(
            checks["role"],
            func.lower(func.trim(TitleNorm.canonical_title))
            == func.lower(title.strip()),
        )
    for kind, name in (
        ("skill", skill),
        ("skill", also_skill),
        ("education", education),
    ):
        if name.strip():
            stmt = stmt.where(requirement_scope(kind, name))
    if years is not None:
        # Compare the extracted integer as text to avoid casting arbitrary evidence.
        value = JobEntities.experience["value"].as_string()
        stmt = stmt.join(JobEntities, JobEntities.job_id == JobPost.id).where(
            cast(value, String) == str(years)
        )
    if since:
        stmt = stmt.where(JobPost.first_seen >= datetime.combine(since, time.min))
    if until and until < date.max:
        stmt = stmt.where(
            JobPost.first_seen < datetime.combine(until + timedelta(days=1), time.min)
        )

    stmt = stmt.where(*market_filters(location, sector, source))
    if seniority.strip():
        stmt = stmt.where(_contains(seniority, JobPost.seniority))
    if q.strip():
        skills = (
            select(JobSkill.job_post_id)
            .join(Skill, Skill.id == JobSkill.skill_id)
            .where(_contains(q, Skill.name))
        )
        stmt = stmt.where(
            or_(
                _contains(
                    q,
                    JobPost.title_raw,
                    TitleNorm.canonical_title,
                    Organization.name,
                    JobPost.description_clean,
                    JobPost.description_raw,
                    JobPost.requirements_raw,
                    JobPost.education,
                ),
                JobPost.id.in_(skills),
            )
        )
    total = db.execute(stmt.with_only_columns(func.count())).scalar_one()
    rows = (
        db.execute(
            stmt.order_by(JobPost.first_seen.desc(), JobPost.id.desc())
            .limit(limit)
            .offset(offset)
        )
        .mappings()
        .all()
    )
    return {
        "items": [_record(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def detail(db: Session, job_id: int):
    row = db.execute(
        _inventory(
            JobPost.url,
            JobPost.source_url,
            JobPost.application_url,
            JobPost.description_raw,
            JobPost.description_clean,
            JobPost.requirements_raw,
            JobPost.education,
            JobPost.repost_count,
            JobPost.tenure,
            TitleNorm.family,
            TitleNorm.id.label("title_id"),
            JobEntities.experience,
        )
        .outerjoin(JobEntities, JobEntities.job_id == JobPost.id)
        .where(JobPost.id == job_id)
    ).one_or_none()
    if row is None:
        return None
    job = _record(row._mapping)
    target, kind = destination(row)
    job.pop("url")
    job.pop("source_url")
    job["listing_url"] = listing_url(row.source_url, row.url)
    job["application_url"] = target if kind == "apply" else None
    exp = job.pop("experience")
    value = exp.get("value") if isinstance(exp, dict) else None
    job["experience_years"] = value if type(value) is int and value >= 0 else None
    job["skills"] = (
        db.execute(
            select(Skill.name)
            .join(JobSkill, JobSkill.skill_id == Skill.id)
            .where(JobSkill.job_post_id == job_id)
            .distinct()
            .order_by(Skill.name)
        )
        .scalars()
        .all()
    )
    return job
