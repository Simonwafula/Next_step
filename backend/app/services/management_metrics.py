"""Read-only catalogue audit. All counts refer to the connected application DB."""

from datetime import datetime, timezone

from sqlalchemy import and_, case, distinct, func, or_, select
from sqlalchemy.orm import Session

from ..db.models import (
    EmployerAccount,
    JobDedupeMap,
    JobPost,
    Location,
    Organization,
    TitleNorm,
)

# Stable keys are shared by the API, the console and the audit report.
METRICS = {
    "companies": (
        "Companies recorded",
        "All organization records, including those without active vacancies.",
    ),
    "hiring": (
        "Companies hiring",
        "Distinct named organizations linked to active vacancies.",
    ),
    "employers": (
        "Registered employers",
        "Employer accounts linked to an organization, including unverified accounts.",
    ),
    "roles": (
        "Active roles",
        "Distinct standardized titles on active vacancies, ignoring case and outer spaces.",
    ),
    "active": (
        "Active vacancies",
        "Posts marked active after confirmed merges. Open status on employer sites is unverified.",
    ),
    "inactive": (
        "Inactive vacancies",
        "Posts marked inactive after confirmed merges, regardless of why they closed.",
    ),
    "indexed": (
        "Indexed postings",
        "All stored posting rows, including confirmed duplicates.",
    ),
    "merged": (
        "Merged duplicates",
        "Non-primary rows explicitly marked merged. Excluded from vacancy counts.",
    ),
    "pending": (
        "Possible duplicates",
        "Unresolved pairs pointing to another posting. Still counted separately.",
    ),
}

COVERAGE = {
    "company": ("Company", "Linked to a named organization."),
    "role": ("Standardized role", "Linked to a non-empty canonical job title."),
    "place": (
        "Location",
        "Has a recorded city or region. A country alone does not qualify.",
    ),
    "salary": (
        "Advertised salary",
        "At least one positive salary bound on the posting. Estimates are excluded.",
    ),
}


def known_value(column):
    return func.lower(func.trim(func.coalesce(column, ""))).not_in(
        ["", "unknown", "unknown company", "unspecified", "n/a", "none"]
    )


def _count(condition):
    return func.count(case((condition, 1)))


def retained_post():
    """Requires a left join to JobDedupeMap by posting ID."""
    return or_(
        JobDedupeMap.job_id.is_(None),
        JobDedupeMap.canonical_job_id == JobPost.id,
        JobDedupeMap.status != "merged",
    )


def coverage_checks():
    return {
        "company": known_value(Organization.name),
        "role": known_value(TitleNorm.canonical_title),
        "place": or_(known_value(Location.city), known_value(Location.region)),
        "salary": or_(
            func.coalesce(JobPost.salary_min, 0) > 0,
            func.coalesce(JobPost.salary_max, 0) > 0,
        ),
    }


def catalogue_snapshot(db: Session, *, include_audit: bool) -> dict:
    """One statement, no per-job reads and no joins to multi-valued attributes."""
    other = JobDedupeMap.canonical_job_id != JobPost.id
    merged = and_(other, JobDedupeMap.status == "merged")
    retained = retained_post()
    active = and_(retained, JobPost.is_active.is_(True))
    named = known_value(Organization.name)
    titled = known_value(TitleNorm.canonical_title)
    columns = [
        select(func.count(Organization.id))
        .correlate(None)
        .scalar_subquery()
        .label("companies"),
        select(func.count(EmployerAccount.id))
        .join(Organization, Organization.id == EmployerAccount.org_id)
        .correlate(None)
        .scalar_subquery()
        .label("employers"),
        func.count(distinct(case((and_(active, named), Organization.id)))).label(
            "hiring"
        ),
        func.count(
            distinct(
                case(
                    (
                        and_(active, titled),
                        func.lower(func.trim(TitleNorm.canonical_title)),
                    )
                )
            )
        ).label("roles"),
        _count(active).label("active"),
        _count(and_(retained, JobPost.is_active.is_(False))).label("inactive"),
        func.max(JobPost.last_seen).label("last_seen"),
    ]
    if include_audit:
        columns.extend(
            [
                func.count(JobPost.id).label("indexed"),
                _count(and_(retained, Organization.id.is_(None))).label("unlinked"),
                _count(and_(active, Organization.id.is_(None))).label(
                    "unlinked_active"
                ),
                _count(merged).label("merged"),
                _count(and_(other, JobDedupeMap.status == "pending")).label("pending"),
                *(
                    _count(and_(active, check)).label(key)
                    for key, check in coverage_checks().items()
                ),
            ]
        )
    stmt = (
        select(*columns)
        .select_from(JobPost)
        .outerjoin(JobDedupeMap, JobDedupeMap.job_id == JobPost.id)
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
    )
    if include_audit:
        stmt = stmt.outerjoin(Location, Location.id == JobPost.location_id)
    row = db.execute(stmt).mappings().one()
    last = row["last_seen"]
    if last and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "last_seen": last.isoformat() if last else None,
        "metrics": {
            key: {"label": label, "definition": definition, "count": row[key]}
            for key, (label, definition) in METRICS.items()
            if key in row
        },
    }
    if include_audit:
        result["unlinked"] = {
            "total": row["unlinked"],
            "active": row["unlinked_active"],
        }
        total = row["active"]
        result["coverage"] = {
            key: {
                "label": label,
                "definition": definition,
                "present": row[key],
                "missing": total - row[key],
                "percent": round(100 * row[key] / total, 1) if total else None,
            }
            for key, (label, definition) in COVERAGE.items()
        }
    return result
