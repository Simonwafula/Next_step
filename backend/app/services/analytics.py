from collections import Counter
from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import select, func, desc, text, or_
from sqlalchemy.orm import Session

from ..db.models import (
    JobPost,
    JobEntities,
    Location,
    Organization,
    RoleEvolution,
    Skill,
    SkillTrendsMonthly,
    TitleAdjacency,
    TitleNorm,
    JobSkill,
)


SKILL_TREND_MONTHS_BACK = 2


def _window_start_month(now: datetime, months_back: int) -> datetime:
    year, month = now.year, now.month - months_back
    while month <= 0:
        month += 12
        year -= 1
    return datetime(year, month, 1)


def aggregate_skill_trends(
    db: Session,
    *,
    full: bool = False,
    months_back: int = SKILL_TREND_MONTHS_BACK,
    now: datetime | None = None,
):
    """
    Populate SkillTrendsMonthly from JobEntities.
    Aggregation: count occurrences of skills per role family per month.

    AUD-37: by default only the months from ``months_back`` ago onward are
    recomputed. A month's shares depend only on that month's postings, so the
    recomputed rows are exact and older months are left as they are. Pass
    ``full=True`` to rebuild the whole table.
    """
    window_start = None
    if not full:
        window_start = _window_start_month(now or datetime.utcnow(), months_back)

    # 1. Fetch raw entity data
    stmt = (
        select(JobPost.first_seen, TitleNorm.family, JobEntities.skills)
        .join(TitleNorm, JobPost.title_norm_id == TitleNorm.id)
        .join(JobEntities, JobPost.id == JobEntities.job_id)
    )
    if window_start is not None:
        stmt = stmt.where(JobPost.first_seen >= window_start)

    rows = db.execute(stmt).all()
    if not rows:
        return {"status": "warning", "message": "No entity data found for aggregation"}

    data = []
    for dt, family, skills in rows:
        month = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        # skills is stored as JSONB list
        for skill in skills or []:
            name = skill.get("value", skill) if isinstance(skill, dict) else skill
            if name:
                data.append({"month": month, "family": family, "skill": str(name)})

    df = pd.DataFrame(data)
    if df.empty:
        return {"status": "warning", "message": "No skills extracted for aggregation"}

    # 2. Group and count
    counts = df.groupby(["month", "family", "skill"]).size().reset_index(name="count")

    # 3. Compute share = skill_count / total_skill_mentions_in_family_month
    # Each row in `counts` is one (month, family, skill) triple.
    # Share = this skill's count / sum of all skill counts in that bucket.
    family_month_totals = (
        counts.groupby(["month", "family"])["count"].sum().rename("total")
    )
    counts = counts.join(family_month_totals, on=["month", "family"])
    counts["share"] = (counts["count"] / counts["total"]).round(4)

    # 4. Save to SkillTrendsMonthly
    if window_start is None:
        db.execute(text("DELETE FROM skill_trends_monthly"))
    else:
        db.execute(
            text("DELETE FROM skill_trends_monthly WHERE month >= :start"),
            {"start": window_start},
        )

    for _, row in counts.iterrows():
        trend = SkillTrendsMonthly(
            skill=row["skill"],
            title_norm=row["family"],
            month=row["month"],
            count=int(row["count"]),
            share=float(row["share"]),
        )
        db.add(trend)

    db.commit()
    return {
        "status": "success",
        "count": len(counts),
        "window_start": window_start.date().isoformat() if window_start else None,
    }


def generate_role_evolution(db: Session, top_k: int = 10):
    """Compute top-K skills per role family per month from JobEntities.

    Replaces the previous stub that deleted the table and returned no data.
    """
    stmt = (
        select(JobPost.first_seen, TitleNorm.family, JobEntities.skills)
        .join(TitleNorm, JobPost.title_norm_id == TitleNorm.id)
        .join(JobEntities, JobPost.id == JobEntities.job_id)
        .where(JobPost.is_active.is_(True))
    )
    rows = db.execute(stmt).all()
    if not rows:
        return {"status": "warning", "message": "No entity data for role evolution"}

    # Group skills by (month, family)
    bucket: dict[tuple, Counter] = {}
    for dt, family, skills in rows:
        if not family or not skills:
            continue
        month = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        key = (month, family)
        if key not in bucket:
            bucket[key] = Counter()
        for s in skills or []:
            name = s.get("value", s) if isinstance(s, dict) else s
            if name:
                bucket[key][str(name)] += 1

    db.execute(text("DELETE FROM role_evolution"))

    inserted = 0
    for (month, family), counts in bucket.items():
        top_skills = dict(counts.most_common(top_k))
        row = RoleEvolution(
            title_norm=family,
            month=month,
            top_skills=top_skills,
        )
        db.add(row)
        inserted += 1

    db.commit()
    return {"status": "success", "rows_inserted": inserted}


def refresh_analytics_baseline(db: Session):
    """Main entry point for CLI to refresh all analytics tables."""
    skill_results = aggregate_skill_trends(db)
    generate_role_evolution(db)

    status = "success" if skill_results["status"] == "success" else "warning"
    return {
        "status": status,
        "message": f"Analytics baseline refreshed. Skill trends: {skill_results.get('count', 0)} rows.",
    }


def get_skill_trends(
    db: Session,
    role_family: str | None = None,
    months: int = 6,
    limit: int = 50,
) -> dict:
    since = datetime.utcnow().replace(day=1) - timedelta(days=30 * max(months, 1))
    stmt = select(SkillTrendsMonthly).where(SkillTrendsMonthly.month >= since)
    if role_family:
        stmt = stmt.where(SkillTrendsMonthly.title_norm == role_family)
    rows = (
        db.execute(
            stmt.order_by(
                desc(SkillTrendsMonthly.month), desc(SkillTrendsMonthly.count)
            ).limit(limit)
        )
        .scalars()
        .all()
    )
    return {
        "role_family": role_family,
        "items": [
            {
                "skill": row.skill,
                "role_family": row.title_norm,
                "month": row.month.date().isoformat() if row.month else None,
                "count": row.count,
                "share": row.share,
            }
            for row in rows
        ],
    }


def get_role_evolution(
    db: Session,
    role_family: str | None = None,
    months: int = 6,
    limit: int = 24,
) -> dict:
    since = datetime.utcnow().replace(day=1) - timedelta(days=30 * max(months, 1))
    stmt = select(RoleEvolution).where(RoleEvolution.month >= since)
    if role_family:
        stmt = stmt.where(RoleEvolution.title_norm == role_family)
    rows = (
        db.execute(stmt.order_by(desc(RoleEvolution.month)).limit(limit))
        .scalars()
        .all()
    )
    return {
        "role_family": role_family,
        "items": [
            {
                "role_family": row.title_norm,
                "month": row.month.date().isoformat() if row.month else None,
                "top_skills": row.top_skills or {},
            }
            for row in rows
        ],
    }


def get_title_adjacency(db: Session, title: str | None = None, limit: int = 25) -> dict:
    stmt = select(TitleAdjacency)
    if title:
        stmt = stmt.where(
            (TitleAdjacency.title_a == title) | (TitleAdjacency.title_b == title)
        )
    rows = (
        db.execute(stmt.order_by(desc(TitleAdjacency.similarity)).limit(limit))
        .scalars()
        .all()
    )
    return {
        "title": title,
        "items": [
            {
                "title_a": row.title_a,
                "title_b": row.title_b,
                "similarity": row.similarity,
            }
            for row in rows
        ],
    }


def _bucket_label(value: datetime, period: str) -> str:
    if period == "daily":
        return value.strftime("%Y-%m-%d")
    if period == "quarterly":
        quarter = ((value.month - 1) // 3) + 1
        return f"{value.year}-Q{quarter}"
    if period == "annual":
        return value.strftime("%Y")
    return value.strftime("%Y-%m")


def _counter_items(
    counts: Counter,
    *,
    total: int,
    key_name: str,
    limit: int,
) -> list[dict]:
    if total <= 0:
        total = sum(counts.values())
    return [
        {
            key_name: key,
            "count": int(count),
            "share_pct": round((int(count) / total) * 100, 1) if total else 0.0,
        }
        for key, count in counts.most_common(limit)
    ]


def _salary_summary(values: list[float]) -> dict:
    return {
        "count": len(values),
        "median": _median(values),
        "minimum": min(values) if values else None,
        "maximum": max(values) if values else None,
    }


def _sample_confidence(sample_size: int) -> str:
    if sample_size >= 100:
        return "high"
    if sample_size >= 30:
        return "medium"
    if sample_size > 0:
        return "low"
    return "none"


def get_operations_intelligence_rollup(
    db: Session,
    *,
    query: str | None = None,
    role_family: str | None = None,
    period: str = "monthly",
    window_days: int = 365,
    limit: int = 10,
) -> dict:
    """Visual-ready labor-market rollup for admin operations dashboards."""
    allowed_periods = {"daily", "monthly", "quarterly", "annual"}
    if period not in allowed_periods:
        period = "monthly"

    since = datetime.utcnow() - timedelta(days=max(window_days, 1))
    stmt = (
        select(
            JobPost.id,
            JobPost.first_seen,
            JobPost.title_raw,
            JobPost.source,
            JobPost.salary_min,
            JobPost.salary_max,
            TitleNorm.family,
            TitleNorm.canonical_title,
            Organization.name,
            Organization.sector,
            Location.city,
            Location.region,
            Location.raw,
        )
        .select_from(JobPost)
        .outerjoin(TitleNorm, TitleNorm.id == JobPost.title_norm_id)
        .outerjoin(Organization, Organization.id == JobPost.org_id)
        .outerjoin(Location, Location.id == JobPost.location_id)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
    )

    clean_query = query.strip() if query else None
    if clean_query:
        pattern = f"%{clean_query}%"
        stmt = stmt.where(
            or_(
                JobPost.title_raw.ilike(pattern),
                JobPost.description_raw.ilike(pattern),
                JobPost.requirements_raw.ilike(pattern),
                TitleNorm.family.ilike(pattern),
                TitleNorm.canonical_title.ilike(pattern),
                Organization.name.ilike(pattern),
            )
        )
    if role_family:
        stmt = stmt.where(TitleNorm.family == role_family)

    rows = db.execute(stmt.order_by(JobPost.first_seen)).all()
    job_ids = [row.id for row in rows]

    job_bucket: dict[int, str] = {}
    bucket_counts: dict[str, dict[str, Counter]] = {}
    overall_skills: Counter = Counter()
    overall_companies: Counter = Counter()
    overall_titles: Counter = Counter()
    overall_sectors: Counter = Counter()
    overall_locations: Counter = Counter()
    source_mix: Counter = Counter()
    salary_min_values: list[float] = []
    salary_max_values: list[float] = []

    oldest_seen = None
    newest_seen = None

    for row in rows:
        first_seen = row.first_seen
        if not first_seen:
            continue
        bucket = _bucket_label(first_seen, period)
        job_bucket[row.id] = bucket
        if bucket not in bucket_counts:
            bucket_counts[bucket] = {
                "jobs": Counter(),
                "skills": Counter(),
                "companies": Counter(),
            }
        bucket_counts[bucket]["jobs"]["count"] += 1

        oldest_seen = (
            first_seen if oldest_seen is None else min(oldest_seen, first_seen)
        )
        newest_seen = (
            first_seen if newest_seen is None else max(newest_seen, first_seen)
        )

        if row.name:
            company = str(row.name)
            overall_companies[company] += 1
            bucket_counts[bucket]["companies"][company] += 1
        if row.canonical_title or row.title_raw:
            overall_titles[str(row.canonical_title or row.title_raw)] += 1
        if row.sector:
            overall_sectors[str(row.sector)] += 1
        location = row.city or row.region or row.raw
        if location:
            overall_locations[str(location)] += 1
        source_mix[str(row.source or "unknown")] += 1
        if row.salary_min is not None:
            salary_min_values.append(float(row.salary_min))
        if row.salary_max is not None:
            salary_max_values.append(float(row.salary_max))

    if job_ids:
        skill_rows = db.execute(
            select(JobSkill.job_post_id, Skill.name)
            .join(Skill, Skill.id == JobSkill.skill_id)
            .where(JobSkill.job_post_id.in_(job_ids))
        ).all()
        for job_id, skill_name in skill_rows:
            if not skill_name:
                continue
            bucket = job_bucket.get(job_id)
            if not bucket:
                continue
            skill = str(skill_name)
            overall_skills[skill] += 1
            bucket_counts[bucket]["skills"][skill] += 1

    series = []
    for bucket in sorted(bucket_counts):
        counts = bucket_counts[bucket]
        job_count = counts["jobs"]["count"]
        skill_mentions = sum(counts["skills"].values())
        series.append(
            {
                "bucket": bucket,
                "job_count": int(job_count),
                "skill_mentions": int(skill_mentions),
                "top_skills": _counter_items(
                    counts["skills"],
                    total=skill_mentions,
                    key_name="skill",
                    limit=5,
                ),
                "top_companies": _counter_items(
                    counts["companies"],
                    total=job_count,
                    key_name="company",
                    limit=3,
                ),
            }
        )

    sample_size = len(job_bucket)
    return {
        "query": clean_query,
        "role_family": role_family,
        "period": period,
        "window_days": window_days,
        "sample": {
            "job_count": sample_size,
            "bucket_count": len(series),
            "date_range": {
                "from": oldest_seen.date().isoformat() if oldest_seen else None,
                "to": newest_seen.date().isoformat() if newest_seen else None,
            },
            "confidence_note": _sample_confidence(sample_size),
        },
        "series": series,
        "top_skills": _counter_items(
            overall_skills,
            total=sum(overall_skills.values()),
            key_name="skill",
            limit=limit,
        ),
        "top_companies": _counter_items(
            overall_companies,
            total=sample_size,
            key_name="company",
            limit=limit,
        ),
        "top_titles": _counter_items(
            overall_titles,
            total=sample_size,
            key_name="title",
            limit=limit,
        ),
        "top_sectors": _counter_items(
            overall_sectors,
            total=sample_size,
            key_name="sector",
            limit=limit,
        ),
        "top_locations": _counter_items(
            overall_locations,
            total=sample_size,
            key_name="location",
            limit=limit,
        ),
        "source_mix": _counter_items(
            source_mix,
            total=sample_size,
            key_name="source",
            limit=limit,
        ),
        "salary": {
            "min_salary": _salary_summary(salary_min_values),
            "max_salary": _salary_summary(salary_max_values),
        },
    }


def _top_counts(counts: dict[str, int], top_n: int) -> list[tuple[str, int]]:
    return Counter(counts).most_common(top_n)


def _calculate_overlap(
    recent: list[tuple[str, int]], baseline: list[tuple[str, int]]
) -> float:
    recent_keys = {key for key, _ in recent}
    baseline_keys = {key for key, _ in baseline}
    if not recent_keys or not baseline_keys:
        return 0.0
    return len(recent_keys & baseline_keys) / max(len(recent_keys), len(baseline_keys))


def _fetch_skill_counts(
    db: Session,
    since: datetime,
    until: datetime | None = None,
) -> dict[str, int]:
    stmt = (
        select(Skill.name, func.count(JobSkill.id))
        .join(JobSkill, JobSkill.skill_id == Skill.id)
        .join(JobPost, JobPost.id == JobSkill.job_post_id)
        .where(JobPost.first_seen >= since)
        .group_by(Skill.name)
    )
    if until is not None:
        stmt = stmt.where(JobPost.first_seen < until)
    return {name: count for name, count in db.execute(stmt).all() if name}


def _fetch_title_counts(
    db: Session,
    since: datetime,
    until: datetime | None = None,
) -> dict[str, int]:
    stmt = (
        select(TitleNorm.family, func.count(JobPost.id))
        .join(JobPost, JobPost.title_norm_id == TitleNorm.id)
        .where(JobPost.first_seen >= since)
        .group_by(TitleNorm.family)
    )
    if until is not None:
        stmt = stmt.where(JobPost.first_seen < until)
    return {name: count for name, count in db.execute(stmt).all() if name}


def _fetch_salary_series(
    db: Session,
    since: datetime,
    until: datetime | None = None,
) -> list[float]:
    stmt = (
        select(JobPost.salary_min)
        .where(JobPost.first_seen >= since)
        .where(JobPost.salary_min.is_not(None))
    )
    if until is not None:
        stmt = stmt.where(JobPost.first_seen < until)
    return [value for (value,) in db.execute(stmt).all() if value]


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    values = sorted(values)
    mid = len(values) // 2
    if len(values) % 2 == 1:
        return float(values[mid])
    return (values[mid - 1] + values[mid]) / 2.0


def get_intelligence_metadata(
    db: Session,
    role_family: str | None = None,
    window_days: int = 180,
) -> dict:
    """Return standardised intelligence provenance metadata (T-DS-925).

    Every intelligence API response should include this block so consumers
    can understand the date range, sample size, source mix, and confidence.
    """
    since = datetime.utcnow() - timedelta(days=window_days)

    stmt = (
        select(
            func.count(JobPost.id),
            func.min(JobPost.first_seen),
            func.max(JobPost.first_seen),
        )
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
    )
    if role_family:
        stmt = stmt.join(TitleNorm, JobPost.title_norm_id == TitleNorm.id).where(
            TitleNorm.family == role_family
        )

    total, oldest, newest = db.execute(stmt).one()
    total = total or 0

    # Source mix: top 5 sources by count
    src_stmt = (
        select(JobPost.source, func.count(JobPost.id))
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(JobPost.source)
        .order_by(desc(func.count(JobPost.id)))
        .limit(5)
    )
    if role_family:
        src_stmt = src_stmt.join(
            TitleNorm, JobPost.title_norm_id == TitleNorm.id
        ).where(TitleNorm.family == role_family)
    source_mix = [
        {"source": src, "count": cnt} for src, cnt in db.execute(src_stmt).all()
    ]

    # Confidence note
    if total >= 100:
        confidence_note = "high"
    elif total >= 30:
        confidence_note = "medium"
    else:
        confidence_note = "low — interpret with caution"

    # T-DS-923: Geography distribution (top cities/regions)
    geo_stmt = (
        select(Location.city, Location.region, func.count(JobPost.id))
        .join(Location, JobPost.location_id == Location.id)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(Location.city, Location.region)
        .order_by(desc(func.count(JobPost.id)))
        .limit(10)
    )
    if role_family:
        geo_stmt = geo_stmt.join(
            TitleNorm, JobPost.title_norm_id == TitleNorm.id
        ).where(TitleNorm.family == role_family)
    geography = [
        {"city": city, "region": region, "count": cnt}
        for city, region, cnt in db.execute(geo_stmt).all()
        if city or region
    ]

    # T-DS-923: Sector distribution (top org sectors)
    sector_stmt = (
        select(Organization.sector, func.count(JobPost.id))
        .join(Organization, JobPost.org_id == Organization.id)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .where(Organization.sector.is_not(None))
        .group_by(Organization.sector)
        .order_by(desc(func.count(JobPost.id)))
        .limit(10)
    )
    if role_family:
        sector_stmt = sector_stmt.join(
            TitleNorm, JobPost.title_norm_id == TitleNorm.id
        ).where(TitleNorm.family == role_family)
    sector_distribution = [
        {"sector": sec, "count": cnt} for sec, cnt in db.execute(sector_stmt).all()
    ]

    # T-DS-923: Coverage gaps — role families with < 10 active jobs
    gap_stmt = (
        select(TitleNorm.family, func.count(JobPost.id).label("cnt"))
        .join(TitleNorm, JobPost.title_norm_id == TitleNorm.id)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(TitleNorm.family)
        .having(func.count(JobPost.id) < 10)
        .order_by(func.count(JobPost.id))
        .limit(20)
    )
    coverage_gaps = [
        {"role_family": fam, "job_count": cnt}
        for fam, cnt in db.execute(gap_stmt).all()
    ]

    return {
        "sample_size": total,
        "date_range": {
            "from": oldest.date().isoformat() if oldest else None,
            "to": newest.date().isoformat() if newest else None,
            "window_days": window_days,
        },
        "source_mix": source_mix,
        "geography": geography,
        "sector_distribution": sector_distribution,
        "coverage_gaps": coverage_gaps,
        "confidence_note": confidence_note,
        "role_family": role_family,
    }


def get_representativeness_report(
    db: Session,
    *,
    window_days: int = 180,
    top_n: int = 5,
) -> dict:
    """Summarise source/sector/geography coverage for admin quality review."""
    since = datetime.utcnow() - timedelta(days=max(window_days, 1))

    total_jobs = (
        db.execute(
            select(func.count(JobPost.id))
            .where(JobPost.is_active.is_(True))
            .where(JobPost.first_seen >= since)
        ).scalar()
        or 0
    )

    source_rows = db.execute(
        select(JobPost.source, func.count(JobPost.id))
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(JobPost.source)
        .order_by(desc(func.count(JobPost.id)))
    ).all()

    sector_rows = db.execute(
        select(Organization.sector, func.count(JobPost.id))
        .select_from(JobPost)
        .join(Organization, Organization.id == JobPost.org_id, isouter=True)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(Organization.sector)
        .order_by(desc(func.count(JobPost.id)))
    ).all()

    geography_expr = func.coalesce(Location.region, Location.city, Location.raw)
    geography_rows = db.execute(
        select(geography_expr, func.count(JobPost.id))
        .select_from(JobPost)
        .join(Location, Location.id == JobPost.location_id, isouter=True)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= since)
        .group_by(geography_expr)
        .order_by(desc(func.count(JobPost.id)))
    ).all()

    jobs_with_sector = sum(int(count) for sector, count in sector_rows if sector)
    jobs_with_geography = sum(
        int(count) for geography, count in geography_rows if geography
    )
    sector_coverage_pct = (
        round((jobs_with_sector / total_jobs) * 100, 1) if total_jobs else 0.0
    )
    geography_coverage_pct = (
        round((jobs_with_geography / total_jobs) * 100, 1) if total_jobs else 0.0
    )

    def _mix(rows: list[tuple[object, int]], *, unknown_label: str) -> list[dict]:
        items = []
        for key, count in rows[:top_n]:
            label = (
                str(key).strip()
                if key is not None and str(key).strip()
                else unknown_label
            )
            share = round((int(count) / total_jobs) * 100, 1) if total_jobs else 0.0
            items.append({"label": label, "count": int(count), "share_pct": share})
        return items

    source_mix = _mix(source_rows, unknown_label="unknown_source")
    sector_mix = _mix(sector_rows, unknown_label="unknown_sector")
    geography_mix = _mix(geography_rows, unknown_label="unknown_location")

    top_source_share = source_mix[0]["share_pct"] if source_mix else 0.0
    unknown_sector_share = (
        round(((total_jobs - jobs_with_sector) / total_jobs) * 100, 1)
        if total_jobs
        else 0.0
    )
    unknown_geography_share = (
        round(((total_jobs - jobs_with_geography) / total_jobs) * 100, 1)
        if total_jobs
        else 0.0
    )

    coverage_gaps = []
    if unknown_sector_share >= 40.0:
        coverage_gaps.append(
            {
                "dimension": "sector",
                "severity": "warning",
                "message": "Large share of jobs lack sector attribution.",
                "share_pct": unknown_sector_share,
            }
        )
    if unknown_geography_share >= 35.0:
        coverage_gaps.append(
            {
                "dimension": "geography",
                "severity": "warning",
                "message": "Large share of jobs lack a reliable geography tag.",
                "share_pct": unknown_geography_share,
            }
        )
    if top_source_share >= 70.0:
        coverage_gaps.append(
            {
                "dimension": "source_mix",
                "severity": "warning",
                "message": "One source dominates the active job sample.",
                "share_pct": top_source_share,
            }
        )

    return {
        "window_days": window_days,
        "sample_size": int(total_jobs),
        "source_mix": source_mix,
        "sector_mix": sector_mix,
        "geography_mix": geography_mix,
        "trend_6m": _build_representativeness_trend(
            db,
            months=6,
        ),
        "coverage": {
            "sector": {
                "jobs_with_sector": int(jobs_with_sector),
                "coverage_pct": sector_coverage_pct,
                "unknown_share_pct": unknown_sector_share,
            },
            "geography": {
                "jobs_with_geography": int(jobs_with_geography),
                "coverage_pct": geography_coverage_pct,
                "unknown_share_pct": unknown_geography_share,
            },
        },
        "coverage_gaps": coverage_gaps,
        "status": "warning" if coverage_gaps else "healthy",
    }


def _build_representativeness_trend(
    db: Session,
    *,
    months: int = 6,
) -> list[dict]:
    months = max(months, 1)
    now = datetime.utcnow()
    current_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_starts = []
    for offset in range(months - 1, -1, -1):
        month = current_month.month - offset
        year = current_month.year
        while month <= 0:
            month += 12
            year -= 1
        month_starts.append(datetime(year, month, 1))

    rows = db.execute(
        select(
            JobPost.first_seen,
            JobPost.source,
            Organization.sector,
            func.coalesce(Location.region, Location.city, Location.raw),
        )
        .select_from(JobPost)
        .join(Organization, Organization.id == JobPost.org_id, isouter=True)
        .join(Location, Location.id == JobPost.location_id, isouter=True)
        .where(JobPost.is_active.is_(True))
        .where(JobPost.first_seen >= month_starts[0])
    ).all()

    buckets: dict[str, dict[str, object]] = {
        month.strftime("%Y-%m"): {
            "month": month.strftime("%Y-%m"),
            "sample_size": 0,
            "jobs_with_sector": 0,
            "jobs_with_geography": 0,
            "source_counts": Counter(),
        }
        for month in month_starts
    }

    for first_seen, source, sector, geography in rows:
        if not first_seen:
            continue
        bucket_key = first_seen.strftime("%Y-%m")
        bucket = buckets.get(bucket_key)
        if not bucket:
            continue
        bucket["sample_size"] = int(bucket["sample_size"]) + 1
        if sector:
            bucket["jobs_with_sector"] = int(bucket["jobs_with_sector"]) + 1
        if geography:
            bucket["jobs_with_geography"] = int(bucket["jobs_with_geography"]) + 1
        cast_counts = bucket["source_counts"]
        if isinstance(cast_counts, Counter):
            cast_counts[str(source or "unknown_source")] += 1

    trend = []
    for month_key in sorted(buckets.keys()):
        bucket = buckets[month_key]
        sample_size = int(bucket["sample_size"])
        source_counts = bucket["source_counts"]
        top_source_share = 0.0
        if sample_size and isinstance(source_counts, Counter) and source_counts:
            top_source_share = round(
                (source_counts.most_common(1)[0][1] / sample_size) * 100,
                1,
            )
        trend.append(
            {
                "month": month_key,
                "sample_size": sample_size,
                "sector_coverage_pct": round(
                    (int(bucket["jobs_with_sector"]) / sample_size) * 100,
                    1,
                )
                if sample_size
                else 0.0,
                "geography_coverage_pct": round(
                    (int(bucket["jobs_with_geography"]) / sample_size) * 100,
                    1,
                )
                if sample_size
                else 0.0,
                "top_source_share_pct": top_source_share,
            }
        )
    return trend


def run_drift_checks(
    db: Session,
    recent_days: int = 30,
    baseline_days: int = 180,
    top_n: int = 20,
) -> dict:
    recent_since = datetime.utcnow() - timedelta(days=max(recent_days, 1))
    baseline_since = datetime.utcnow() - timedelta(
        days=max(baseline_days, recent_days + 1)
    )

    recent_skills = _fetch_skill_counts(db, recent_since)
    baseline_skills = _fetch_skill_counts(db, baseline_since, until=recent_since)
    recent_titles = _fetch_title_counts(db, recent_since)
    baseline_titles = _fetch_title_counts(db, baseline_since, until=recent_since)

    recent_skill_top = _top_counts(recent_skills, top_n)
    baseline_skill_top = _top_counts(baseline_skills, top_n)
    recent_title_top = _top_counts(recent_titles, top_n)
    baseline_title_top = _top_counts(baseline_titles, top_n)

    skill_overlap = _calculate_overlap(recent_skill_top, baseline_skill_top)
    title_overlap = _calculate_overlap(recent_title_top, baseline_title_top)

    recent_salary = _median(_fetch_salary_series(db, recent_since))
    baseline_salary = _median(
        _fetch_salary_series(db, baseline_since, until=recent_since)
    )
    salary_delta = None
    if recent_salary and baseline_salary:
        salary_delta = (recent_salary - baseline_salary) / baseline_salary

    return {
        "status": "success",
        "recent_window_days": recent_days,
        "baseline_window_days": baseline_days,
        "skills": {
            "overlap_ratio": round(skill_overlap, 3),
            "drift_score": round(1 - skill_overlap, 3),
            "recent_top": recent_skill_top,
            "baseline_top": baseline_skill_top,
        },
        "titles": {
            "overlap_ratio": round(title_overlap, 3),
            "drift_score": round(1 - title_overlap, 3),
            "recent_top": recent_title_top,
            "baseline_top": baseline_title_top,
        },
        "salary": {
            "recent_median": recent_salary,
            "baseline_median": baseline_salary,
            "delta_ratio": round(salary_delta, 3) if salary_delta is not None else None,
        },
    }
