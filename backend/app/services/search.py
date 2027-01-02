import logging
import os
import re
from collections import Counter
from pathlib import Path

import numpy as np
import yaml
from sqlalchemy import func, or_, select, union
from sqlalchemy.orm import Session

from ..db.models import (
    JobDedupeMap,
    JobPost,
    JobSkill,
    Skill,
    Location,
    Organization,
    SearchServingLog,
    TitleNorm,
)
from ..normalization.companies import normalize_company_name
from ..ml.embeddings import embed_query
from ..ml.model_registry import (
    get_active_embedding_model,
    is_hash_fallback_active,
)
from ..normalization.titles import get_careers_for_degree, normalize_title
from .guest_search import (
    ADVERT_DESCRIPTION,
    Preferences,
    match_reason,
    preferences,
    publication_date,
)
from .job_links import link_fields
from .ranking import extract_ranking_features, rank_results
from .salary_service import salary_service

logger = logging.getLogger(__name__)

DEFAULT_TOP_SKILL_MIN_CONFIDENCE = 0.68
# AUD-37: relevance ranking is applied to this many newest candidates, then paged.
RANK_CANDIDATE_LIMIT = 200
DEFAULT_SOURCE_QUALITY_SCORES = {
    "greenhouse": 0.97,
    "lever": 0.97,
    "rss": 0.84,
    "gov_careers": 0.78,
    "telegram": 0.58,
    "tender_rss": 0.72,
    "html_generic": 0.62,
}
LISTING_TITLE_PATTERNS = (
    re.compile(r"^jobs?\s+at\s+", re.IGNORECASE),
    re.compile(r"^vacancies\s+at\s+", re.IGNORECASE),
    re.compile(r"^careers?\s+at\s+", re.IGNORECASE),
    re.compile(r"^job opportunities\s+at\s+", re.IGNORECASE),
    re.compile(r"^current opportunities\s+at\s+", re.IGNORECASE),
    re.compile(r"^positions?\s+at\s+", re.IGNORECASE),
    re.compile(r"^openings?\s+at\s+", re.IGNORECASE),
)
GENERIC_LISTING_TITLES = {
    "jobs",
    "vacancies",
    "careers",
    "job opportunities",
    "current opportunities",
    "open positions",
}
LOW_CONFIDENCE_LOCATION_TERMS = {
    "global",
    "international",
    "multiple locations",
    "various locations",
    "nationwide",
}
_SOURCE_QUALITY_CACHE: dict[str, float] | None = None


def escape_like(value: str) -> str:
    """Escape LIKE wildcards in user-provided values (M-07)."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_search_response(
    results: list[dict],
    **extra: object,
) -> dict[str, object]:
    """Return the canonical public search payload shape."""
    payload: dict[str, object] = {
        "results": results,
        # Back-compat for older consumers still reading `jobs`.
        "jobs": results,
    }
    payload.update(extra)
    return payload


def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors"""
    a = np.array(a)
    b = np.array(b)
    if np.linalg.norm(a) == 0 or np.linalg.norm(b) == 0:
        return 0.0
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def _bounded_score(value: float | int | None, default: float) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, score))


def _load_source_quality_scores() -> dict[str, float]:
    global _SOURCE_QUALITY_CACHE
    if _SOURCE_QUALITY_CACHE is not None:
        return _SOURCE_QUALITY_CACHE

    scores: dict[str, float] = {}
    ingestion_dir = Path(__file__).resolve().parents[1] / "ingestion"
    config_paths = (
        ingestion_dir / "sources.yaml",
        ingestion_dir / "government_sources.yaml",
    )
    for path in config_paths:
        if not path.exists():
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                payload = yaml.safe_load(handle) or {}
        except Exception:
            continue
        for src in payload.get("sources", []):
            source_key = str(
                src.get("source") or src.get("name") or src.get("org") or ""
            ).strip()
            if not source_key:
                continue
            source_type = str(src.get("type") or "").strip().lower()
            default = DEFAULT_SOURCE_QUALITY_SCORES.get(source_type, 0.65)
            scores[source_key.lower()] = _bounded_score(
                src.get("source_quality_score"),
                default,
            )

    _SOURCE_QUALITY_CACHE = scores
    return scores


def get_source_quality_score(source: str | None) -> float:
    source_value = (source or "").strip().lower()
    if not source_value:
        return 0.65

    configured_scores = _load_source_quality_scores()
    if source_value in configured_scores:
        return configured_scores[source_value]

    if source_value.startswith("telegram:"):
        return DEFAULT_SOURCE_QUALITY_SCORES["telegram"]
    if source_value in DEFAULT_SOURCE_QUALITY_SCORES:
        return DEFAULT_SOURCE_QUALITY_SCORES[source_value]
    if "greenhouse" in source_value:
        return DEFAULT_SOURCE_QUALITY_SCORES["greenhouse"]
    if "lever" in source_value:
        return DEFAULT_SOURCE_QUALITY_SCORES["lever"]
    if "rss" in source_value:
        return DEFAULT_SOURCE_QUALITY_SCORES["rss"]
    if any(
        token in source_value
        for token in ("career", "jobs", "vacancy", "opportunity", ".co.", ".go.ke")
    ):
        return DEFAULT_SOURCE_QUALITY_SCORES["gov_careers"]
    if "." in source_value:
        return DEFAULT_SOURCE_QUALITY_SCORES["html_generic"]
    return 0.65


def get_source_quality_tier(score: float | None) -> str:
    value = _bounded_score(score, 0.65)
    if value >= 0.85:
        return "high"
    if value >= 0.7:
        return "medium"
    return "low"


def get_top_skill_min_confidence() -> float:
    return _bounded_score(
        os.getenv("NEXTSTEP_TOP_SKILL_MIN_CONFIDENCE"),
        DEFAULT_TOP_SKILL_MIN_CONFIDENCE,
    )


def extract_entity_skills(
    raw_skills: object,
    *,
    min_confidence: float | None = None,
) -> list[dict[str, object]]:
    """Extract normalized skill payloads from JobEntities.skills."""
    threshold = (
        get_top_skill_min_confidence() if min_confidence is None else min_confidence
    )
    if not raw_skills:
        return []

    extracted: list[dict[str, object]] = []
    if isinstance(raw_skills, list):
        for item in raw_skills:
            if isinstance(item, str):
                value = item.strip()
                if value:
                    extracted.append({"value": value, "confidence": None})
                continue
            if not isinstance(item, dict):
                continue
            value = (
                item.get("value")
                or item.get("name")
                or item.get("skill")
                or item.get("text")
            )
            if not isinstance(value, str):
                continue
            normalized = value.strip()
            if not normalized:
                continue
            confidence_raw = item.get("confidence")
            confidence = None
            if confidence_raw is not None:
                try:
                    confidence = float(confidence_raw)
                except (TypeError, ValueError):
                    confidence = None
            if confidence is not None and confidence < threshold:
                continue
            extracted.append({"value": normalized, "confidence": confidence})
        return extracted

    if isinstance(raw_skills, dict):
        for key, confidence_raw in raw_skills.items():
            value = str(key).strip()
            if not value:
                continue
            confidence = None
            if confidence_raw is not None:
                try:
                    confidence = float(confidence_raw)
                except (TypeError, ValueError):
                    confidence = None
            if confidence is not None and confidence < threshold:
                continue
            extracted.append({"value": value, "confidence": confidence})
    return extracted


def infer_location_confidence(location: Location | None) -> str:
    if not location:
        return "low"
    raw = (getattr(location, "raw", None) or "").strip().lower()
    if raw and (raw in LOW_CONFIDENCE_LOCATION_TERMS or "international" in raw):
        return "low"
    if raw and "remote" in raw:
        return "medium"
    if location.city and location.region and location.country:
        return "high"
    if location.city or location.region or raw:
        return "medium"
    return "low"


def is_listing_page_job(job_post: JobPost) -> bool:
    title = (getattr(job_post, "title_raw", None) or "").strip().lower()
    if not title:
        return False
    if title in GENERIC_LISTING_TITLES:
        return True
    return any(pattern.match(title) for pattern in LISTING_TITLE_PATTERNS)


def has_company_noise(org: Organization | None) -> bool:
    if not org or not getattr(org, "name", None):
        return False
    raw_name = str(org.name).strip()
    normalized = normalize_company_name(raw_name)
    if not normalized:
        return True
    raw_lower = raw_name.lower().strip()
    normalized_lower = normalized.lower().strip()
    if raw_lower == normalized_lower:
        return False
    return any(pattern.match(raw_lower) for pattern in LISTING_TITLE_PATTERNS)


def build_job_data_quality(
    job_post: JobPost,
    org: Organization | None,
    location: Location | None,
    *,
    dedupe_cluster_id: int | None = None,
) -> dict[str, object]:
    location_confidence = infer_location_confidence(location)
    description_text = (
        getattr(job_post, "description_clean", None)
        or getattr(job_post, "description_raw", None)
        or ""
    ).strip()
    description_length = len(description_text)
    is_duplicate_candidate = bool(
        dedupe_cluster_id is not None
        and dedupe_cluster_id != getattr(job_post, "id", None)
    )
    has_rich_description = bool(description_text and description_length >= 250)
    issues: list[str] = []

    listing_page = is_listing_page_job(job_post)
    if listing_page:
        issues.append("listing_page")

    company_noise = has_company_noise(org)
    if company_noise:
        issues.append("company_noise")

    if location_confidence == "low":
        issues.append("location_low_confidence")

    if not description_text:
        issues.append("description_missing")
    elif description_length < 160:
        issues.append("description_short")

    if is_duplicate_candidate:
        issues.append("duplicate_candidate")

    return {
        "flags": {
            "listing_page": listing_page,
            "company_noise": company_noise,
            "location_confidence": location_confidence,
            "dedupe_cluster": dedupe_cluster_id,
            "has_rich_description": has_rich_description,
        },
        "issues": issues,
        "location_confidence": location_confidence,
        "dedupe_cluster_id": dedupe_cluster_id,
        "is_duplicate_candidate": is_duplicate_candidate,
        "description_length": description_length,
    }


def extract_degree_from_query(query: str) -> str | None:
    """Extract degree information from search query"""
    degree_patterns = [
        r"i studied (\w+(?:\s+\w+)*)",
        r"degree in (\w+(?:\s+\w+)*)",
        r"(\w+(?:\s+\w+)*) graduate",
        r"(\w+(?:\s+\w+)*) degree",
        r"background in (\w+(?:\s+\w+)*)",
    ]

    query_lower = query.lower()
    for pattern in degree_patterns:
        match = re.search(pattern, query_lower)
        if match:
            return match.group(1).strip()
    return None


def _skill_overlap(names: set[str]):
    """Count each supported profile skill once, even for duplicate links."""
    name = func.lower(Skill.name)
    return (
        select(JobSkill.job_post_id, func.count(func.distinct(name)).label("hits"))
        .join(Skill, Skill.id == JobSkill.skill_id)
        .where(name.in_(names), JobSkill.confidence >= get_top_skill_min_confidence())
        .group_by(JobSkill.job_post_id)
    )


def search_jobs(
    db: Session,
    q: str = "",
    location: str | None = None,
    seniority: str | None = None,
    title: str | None = None,
    company: str | None = None,
    role_family: str | None = None,
    county: str | None = None,
    sector: str | None = None,
    high_confidence_only: bool = False,
    limit: int = 20,
    offset: int = 0,
    profile_skills: set[str] | None = None,
):
    """Public search (O0): jobs + title/company aggregates for filtering."""

    recent_order = (JobPost.first_seen.desc(), JobPost.id.desc())

    try:
        bind = db.get_bind()
        dialect_name = bind.dialect.name if bind else ""
    except Exception:
        dialect_name = ""
    is_postgres = dialect_name == "postgresql"

    # Base joined query (jobs)
    stmt_jobs = (
        select(JobPost, Organization, Location, TitleNorm)
        .join(Organization, Organization.id == JobPost.org_id, isouter=True)
        .join(Location, Location.id == JobPost.location_id, isouter=True)
        .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True)
        .where(JobPost.available_to_seekers())
    )

    filters = []
    location_condition = None
    if location:
        like_loc = f"%{escape_like(location.lower())}%"
        location_condition = or_(
            Location.city.ilike(like_loc, escape="\\"),
            Location.region.ilike(like_loc, escape="\\"),
            Location.country.ilike(like_loc, escape="\\"),
            Location.raw.ilike(like_loc, escape="\\"),
        )
        filters.append(location_condition)

    seniority_condition = None
    if seniority:
        seniority_condition = JobPost.seniority.ilike(
            f"%{escape_like(seniority.lower())}%", escape="\\"
        )
        filters.append(seniority_condition)

    if role_family:
        filters.append(
            TitleNorm.family.ilike(f"%{escape_like(role_family.lower())}%", escape="\\")
        )

    if county:
        like_county = f"%{escape_like(county.lower())}%"
        filters.append(
            or_(
                Location.region.ilike(like_county, escape="\\"),
                Location.city.ilike(like_county, escape="\\"),
                Location.raw.ilike(like_county, escape="\\"),
            )
        )

    if sector:
        filters.append(
            Organization.sector.ilike(f"%{escape_like(sector.lower())}%", escape="\\")
        )

    if high_confidence_only:
        filters.append(JobPost.quality_score.is_not(None))
        filters.append(JobPost.quality_score >= 0.7)

    # Check if query contains degree information
    degree = extract_degree_from_query(q)
    intent = preferences(q, degree, location or county)
    order = intent.ordering()
    # Explicit preferences come first. Keep jobs without matches eligible.
    if profile_skills and (degree or order):
        overlap = _skill_overlap(profile_skills).subquery()
        stmt_jobs = stmt_jobs.outerjoin(overlap, overlap.c.job_post_id == JobPost.id)
        order.append(func.coalesce(overlap.c.hits, 0).desc())
    if degree:
        degree_query = stmt_jobs.where(*filters) if filters else stmt_jobs
        if title:
            degree_query = degree_query.where(
                func.coalesce(TitleNorm.canonical_title, JobPost.title_raw) == title
            )
        if company:
            degree_query = degree_query.where(
                Organization.name.ilike(f"%{escape_like(company)}%", escape="\\")
            )
        jobs = search_by_degree(
            db, degree, degree_query, seniority, limit + 1, offset, intent, order
        )
        has_more = len(jobs) > limit
        jobs = jobs[:limit]
        clusters = Counter()
        companies = Counter()
        for row in jobs:
            title_value = row.get("title")
            company_value = row.get("organization")
            if title_value:
                clusters[title_value] += 1
            if title_value and company_value:
                companies[(title_value, company_value)] += 1

        return build_search_response(
            jobs,
            total=offset + len(jobs) + int(has_more),
            limit=int(limit),
            offset=int(offset),
            has_more=has_more,
            title_clusters=[
                {"title": t, "count_ads": int(c)} for t, c in clusters.most_common(50)
            ],
            companies_hiring=[
                {"title": t, "company": co, "count_ads": int(c)}
                for (t, co), c in companies.most_common(200)
            ],
            selected={"title": title, "company": company},
            meta={"degree": degree},
        )

    normalized_family = None
    normalized_title = None
    like = None
    like_norm = None
    title_norm_ids = None
    job_text = None
    ids_subq = None

    keyword = intent.keyword
    # Keep each relevance window independent of page size and offset.
    start = (int(offset) // RANK_CANDIDATE_LIMIT) * RANK_CANDIDATE_LIMIT
    end = (
        (int(offset) + int(limit) - 1) // RANK_CANDIDATE_LIMIT + 1
    ) * RANK_CANDIDATE_LIMIT
    if keyword:
        normalized_family, normalized_title = normalize_title(keyword)
        like = f"%{escape_like(keyword.lower())}%"
        like_norm = f"%{escape_like(normalized_title.lower())}%"

        # Postgres query planning for large ORs across multiple joined tables is
        # extremely expensive (it can devolve into full table scans + hash joins).
        # Prefer a title-focused predicate that keeps queries index-friendly.
        if is_postgres and not order:
            title_norm_stmt = select(TitleNorm.id)
            title_norm_clauses = [
                TitleNorm.canonical_title.ilike(like_norm, escape="\\")
            ]
            if normalized_family and normalized_family != "other":
                title_norm_clauses.append(
                    TitleNorm.family.ilike(
                        f"%{escape_like(normalized_family)}%", escape="\\"
                    )
                )
            title_norm_ids = title_norm_stmt.where(or_(*title_norm_clauses)).limit(2000)

            job_text = or_(
                JobPost.title_raw.ilike(like, escape="\\"),
                JobPost.title_norm_id.in_(title_norm_ids),
            )
        else:
            clauses = [
                JobPost.title_raw.ilike(like, escape="\\"),
                ADVERT_DESCRIPTION.ilike(like, escape="\\"),
                JobPost.requirements_raw.ilike(like, escape="\\"),
                TitleNorm.canonical_title.ilike(like_norm, escape="\\"),
            ]
            if normalized_family and normalized_family != "other":
                clauses.append(
                    TitleNorm.family.ilike(
                        f"%{escape_like(normalized_family)}%", escape="\\"
                    )
                )
            job_text = or_(*clauses)

    elif intent.skills:
        job_text = intent.skill_filter()
    elif intent.place:
        # A place-only query has no role to fall back to.
        filters.append(
            or_(
                Location.city.ilike(escape_like(intent.place), escape="\\"),
                Location.region.ilike(escape_like(intent.place), escape="\\"),
                Location.raw.ilike(f"%{escape_like(intent.place)}%", escape="\\"),
            )
        )

    if filters:
        stmt_jobs = stmt_jobs.where(*filters)

    if q and job_text is not None:
        if is_postgres and not order:
            # Fast probe to detect broad queries and pick a safer plan.
            probe_limit = 200
            stmt_probe = (
                select(JobPost.id)
                .select_from(JobPost)
                .join(Organization, Organization.id == JobPost.org_id, isouter=True)
                .join(Location, Location.id == JobPost.location_id, isouter=True)
                .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True)
                .where(JobPost.available_to_seekers())
                .where(job_text)
            )
            if filters:
                stmt_probe = stmt_probe.where(*filters)
            probe_rows = db.execute(
                stmt_probe.order_by(*recent_order).limit(probe_limit)
            ).all()
            is_broad = len(probe_rows) >= probe_limit

            if is_broad:
                stmt_jobs = stmt_jobs.where(job_text)
            else:
                candidate_limit = end + 1
                ids_base = (
                    select(JobPost.id.label("job_id"))
                    .select_from(JobPost)
                    .join(Organization, Organization.id == JobPost.org_id, isouter=True)
                    .join(Location, Location.id == JobPost.location_id, isouter=True)
                    .join(
                        TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True
                    )
                    .where(JobPost.available_to_seekers())
                )
                if filters:
                    ids_base = ids_base.where(*filters)

                # Broad terms like "remote" can match many descriptions. A direct
                # trigram scan + heap fetch across the whole corpus can take
                # multiple seconds. We only need the most-recent matches (we sort
                # by first_seen DESC), so scan a bounded recent window and filter
                # it instead. The window scales with candidate_limit but is
                # capped to keep latency predictable.
                text_scan_limit = min(max(candidate_limit * 100, 5000), 50000)
                recent_desc_subq = (
                    select(
                        JobPost.id.label("job_id"),
                        ADVERT_DESCRIPTION.label("text_value"),
                    )
                    .select_from(JobPost)
                    .join(Organization, Organization.id == JobPost.org_id, isouter=True)
                    .join(Location, Location.id == JobPost.location_id, isouter=True)
                    .join(
                        TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True
                    )
                    .where(JobPost.available_to_seekers())
                )
                if filters:
                    recent_desc_subq = recent_desc_subq.where(*filters)
                recent_desc_subq = (
                    recent_desc_subq.order_by(*recent_order)
                    .limit(text_scan_limit)
                    .subquery()
                )
                recent_req_subq = (
                    select(
                        JobPost.id.label("job_id"),
                        JobPost.requirements_raw.label("text_value"),
                    )
                    .select_from(JobPost)
                    .join(Organization, Organization.id == JobPost.org_id, isouter=True)
                    .join(Location, Location.id == JobPost.location_id, isouter=True)
                    .join(
                        TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True
                    )
                    .where(JobPost.available_to_seekers())
                )
                if filters:
                    recent_req_subq = recent_req_subq.where(*filters)
                recent_req_subq = (
                    recent_req_subq.order_by(*recent_order)
                    .limit(text_scan_limit)
                    .subquery()
                )

                branches = [
                    ids_base.where(JobPost.title_raw.ilike(like, escape="\\"))
                    .order_by(*recent_order)
                    .limit(candidate_limit),
                    select(recent_desc_subq.c.job_id)
                    .where(recent_desc_subq.c.text_value.ilike(like, escape="\\"))
                    .limit(candidate_limit),
                    select(recent_req_subq.c.job_id)
                    .where(recent_req_subq.c.text_value.ilike(like, escape="\\"))
                    .limit(candidate_limit),
                    ids_base.where(
                        TitleNorm.canonical_title.ilike(like_norm, escape="\\")
                    )
                    .order_by(*recent_order)
                    .limit(candidate_limit),
                ]
                if normalized_family and normalized_family != "other":
                    branches.append(
                        ids_base.where(
                            TitleNorm.family.ilike(
                                f"%{escape_like(normalized_family)}%", escape="\\"
                            )
                        )
                        .order_by(*recent_order)
                        .limit(candidate_limit)
                    )

                ids_subq = union(*branches).subquery()
                stmt_jobs = stmt_jobs.where(JobPost.id.in_(select(ids_subq.c.job_id)))
        else:
            stmt_jobs = stmt_jobs.where(job_text)

    # Aggregate facets from a bounded sample so the UI can offer filters without
    # running multiple expensive GROUP BY queries over the full corpus.
    cluster_title_expr = func.coalesce(TitleNorm.canonical_title, JobPost.title_raw)
    county_expr = func.coalesce(Location.region, Location.city, Location.raw)
    facet_limit = 500 if is_postgres else 2000

    stmt_facets = (
        select(
            JobPost.id.label("job_id"),
            cluster_title_expr.label("cluster_title"),
            Organization.name.label("org_name"),
            TitleNorm.family.label("role_family"),
            JobPost.seniority.label("seniority"),
            county_expr.label("county"),
            Organization.sector.label("sector"),
        )
        .select_from(JobPost)
        .join(Organization, Organization.id == JobPost.org_id, isouter=True)
        .join(Location, Location.id == JobPost.location_id, isouter=True)
        .join(TitleNorm, TitleNorm.id == JobPost.title_norm_id, isouter=True)
        .where(JobPost.available_to_seekers())
    )
    if filters:
        stmt_facets = stmt_facets.where(*filters)
    if q and job_text is not None:
        if ids_subq is not None:
            stmt_facets = stmt_facets.where(JobPost.id.in_(select(ids_subq.c.job_id)))
        else:
            stmt_facets = stmt_facets.where(job_text)
    stmt_facets = stmt_facets.order_by(*recent_order).limit(facet_limit)

    facet_rows = db.execute(stmt_facets).all()
    clusters = Counter()
    companies = Counter()
    role_families = Counter()
    seniority_buckets = Counter()
    counties_hiring = Counter()
    sectors_hiring = Counter()

    for (
        _job_id,
        cluster_title,
        org_name,
        role_family_value,
        seniority_value,
        county_value,
        sector_value,
    ) in facet_rows:
        if cluster_title:
            clusters[cluster_title] += 1
        if cluster_title and org_name:
            companies[(cluster_title, org_name)] += 1
        if role_family_value:
            role_families[role_family_value] += 1
        if seniority_value:
            seniority_buckets[seniority_value] += 1
        if county_value:
            counties_hiring[county_value] += 1
        if sector_value:
            sectors_hiring[sector_value] += 1

    # Apply selected refinements for the job list.
    if title:
        stmt_jobs = stmt_jobs.where(cluster_title_expr == title)
    if company:
        stmt_jobs = stmt_jobs.where(
            Organization.name.ilike(f"%{escape_like(company)}%", escape="\\")
        )

    # Default relevance results are ranked over a candidate window before the
    # page is cut (AUD-37), so a strong match beyond the first SQL page surfaces.
    rank_window = not order
    if rank_window:
        window_rows = db.execute(
            stmt_jobs.order_by(*recent_order).offset(start).limit(end - start + 1)
        ).all()
        more_candidates = len(window_rows) > end - start
        rows = window_rows[: end - start]
        has_more = False
    else:
        # Pagination: fetch limit+1 to compute has_more without an extra COUNT.
        page_rows = db.execute(
            stmt_jobs.order_by(*order, *recent_order)
            .limit(int(limit) + 1)
            .offset(int(offset))
        ).all()
        has_more = len(page_rows) > int(limit)
        rows = page_rows[: int(limit)]

    if is_postgres and q:
        # COUNT(*) over a broad ILIKE set can be extremely expensive. Use a cheap
        # lower bound and let the UI rely on `has_more` for pagination.
        total_jobs = int(offset) + len(rows) + (1 if has_more else 0)
    else:
        total_jobs = (
            db.execute(select(func.count()).select_from(stmt_jobs.subquery())).scalar()
            or 0
        )

    # Process results with explanations
    results = []
    # T-DS-985: hard-gate hash-vector fallback from semantic path.
    # Hash vectors are not semantically meaningful; using them for cosine similarity
    # would randomise ranking. Only embed when the real model is active.
    _degraded = is_hash_fallback_active()
    query_embedding = embed_query(q) if (q and not _degraded) else None
    # EMB-01/T-DS-981: resolve the one active model from explicit metadata.
    embedding_metadata = get_active_embedding_model(db)
    embedding_model = embedding_metadata["name"]
    embedding_dimension = int(embedding_metadata["dimension"])

    from ..db.models import JobEmbedding, JobEntities

    job_ids = [jp.id for jp, _org, _loc, _title_norm in rows]
    entities_by_job_id = {}
    if job_ids:
        entities_by_job_id = {
            e.job_id: e
            for e in db.execute(
                select(JobEntities).where(JobEntities.job_id.in_(job_ids))
            )
            .scalars()
            .all()
        }

    dedupe_cluster_by_job_id: dict[int, int] = {}
    if job_ids:
        dedupe_cluster_by_job_id = {
            row.job_id: row.canonical_job_id
            for row in db.execute(
                select(JobDedupeMap).where(JobDedupeMap.job_id.in_(job_ids))
            )
            .scalars()
            .all()
        }

    embeddings_by_job_id = {}
    if job_ids and query_embedding is not None:
        # Fetch embeddings in one query and keep the most recent per job_id.
        emb_rows = (
            db.execute(
                select(JobEmbedding)
                .where(JobEmbedding.job_id.in_(job_ids))
                .where(JobEmbedding.model_name == embedding_model)
                .order_by(JobEmbedding.job_id, JobEmbedding.id.desc())
            )
            .scalars()
            .all()
        )
        for emb in emb_rows:
            embeddings_by_job_id.setdefault(emb.job_id, emb)

    # DS-02: load stored salary rows once for all result cards.
    salary_market = salary_service.load_market_sample(db) if rows else None

    for jp, org, loc, title_norm in rows:
        # Calculate semantic similarity
        similarity_score = 0.0

        emb_record = embeddings_by_job_id.get(jp.id)
        if query_embedding and emb_record and emb_record.vector_json:
            try:
                # In Postgres this would be a real vector;
                # in SQLite it's JSON
                job_vec = emb_record.vector_json
                if isinstance(job_vec, str):
                    # Back-compat: older data stored the vector
                    # as a JSON string.
                    import json

                    job_vec = json.loads(job_vec)
                if isinstance(job_vec, list) and len(job_vec) == embedding_dimension:
                    similarity_score = cosine_similarity(query_embedding, job_vec)
            except Exception:
                similarity_score = 0.0

        # Fetch entities for better explanation
        entities = entities_by_job_id.get(jp.id)

        # Generate explanation
        why_match = match_reason(jp, loc, intent)
        curated_skills = extract_entity_skills(entities.skills if entities else None)
        top_skills = [item["value"] for item in curated_skills[:3]]
        quality_value = (
            float(jp.quality_score) if jp.quality_score is not None else None
        )
        is_high_confidence = bool(quality_value is not None and quality_value >= 0.7)
        dedupe_cluster_id = dedupe_cluster_by_job_id.get(jp.id)
        data_quality = build_job_data_quality(
            jp,
            org,
            loc,
            dedupe_cluster_id=dedupe_cluster_id,
        )
        source_quality_score = get_source_quality_score(jp.source)
        source_quality_tier = get_source_quality_tier(source_quality_score)
        posted_at = publication_date(entities)
        county_value = None
        if loc:
            county_value = loc.region or loc.city or loc.raw

        results.append(
            {
                "id": jp.id,
                "title": jp.title_raw,
                "organization": org.name if org else "Unknown Company",
                "sector": org.sector if org else None,
                "location": format_location(loc),
                "county": county_value,
                "url": jp.url,
                "first_seen": jp.first_seen.isoformat()
                if getattr(jp, "first_seen", None)
                else None,
                "posted_at": posted_at,
                **link_fields(jp),
                **build_salary_fields(
                    jp,
                    loc,
                    role_family=title_norm.family if title_norm else None,
                    market=salary_market,
                ),
                "tenure": jp.tenure,
                "contract_type": jp.tenure,
                "seniority": jp.seniority,
                "role_family": title_norm.family if title_norm else None,
                "why_match": why_match,
                "top_skills": top_skills[:3],
                "quality_score": quality_value,
                "high_confidence": is_high_confidence,
                "quality_tag": (
                    "High confidence"
                    if is_high_confidence
                    and not data_quality["issues"]
                    and source_quality_tier == "high"
                    else (
                        "Needs review"
                        if source_quality_tier == "low"
                        or any(
                            issue in data_quality["issues"]
                            for issue in (
                                "listing_page",
                                "company_noise",
                                "duplicate_candidate",
                                "description_missing",
                            )
                        )
                        else "Medium"
                    )
                ),
                "source_quality_score": round(source_quality_score, 2),
                "source_quality_tier": source_quality_tier,
                "data_quality_flags": data_quality["flags"],
                "data_quality_issues": data_quality["issues"],
                "location_confidence": data_quality["location_confidence"],
                "dedupe_cluster_id": data_quality["dedupe_cluster_id"],
                "is_duplicate_candidate": data_quality["is_duplicate_candidate"],
                "description_length": data_quality["description_length"],
                "similarity_score": round(similarity_score * 100, 1)
                if similarity_score > 0
                else None,
                "skills_found": curated_skills,
                "skills": top_skills,
            }
        )

    # Apply learned ranking with fallback to similarity sort
    user_context = {}
    if location:
        user_context["location"] = location
    if seniority:
        user_context["seniority"] = seniority
    if rank_window:
        hits = {}
        if profile_skills and job_ids:
            hits = dict(
                db.execute(
                    _skill_overlap(profile_skills).where(
                        JobSkill.job_post_id.in_(job_ids)
                    )
                ).all()
            )
        ranked = []
        for i in range(0, len(results), RANK_CANDIDATE_LIMIT):
            window = rank_results(
                results[i : i + RANK_CANDIDATE_LIMIT], q, user_context
            )
            if hits:
                # Stable sort preserves model order among equal skill counts.
                window.sort(key=lambda row: hits.get(row["id"], 0), reverse=True)
            ranked.extend(window)
        results = ranked
        page_start = int(offset) - start
        page_end = page_start + int(limit)
        has_more = len(results) > page_end or more_candidates
        results = results[page_start:page_end]
        if is_postgres and q:
            total_jobs = int(offset) + len(results) + (1 if has_more else 0)

    return build_search_response(
        results,
        meta={"message": "No exact matches found"} if not results else {},
        total=int(total_jobs),
        limit=int(limit),
        offset=int(offset),
        has_more=bool(has_more),
        degraded_mode=bool(_degraded),
        embedding_model={
            "name": embedding_model,
            "version": embedding_metadata.get("version"),
            "dimension": embedding_dimension,
            "source": embedding_metadata.get("source"),
        },
        title_clusters=[
            {"title": title_value, "count_ads": int(count)}
            for title_value, count in clusters.most_common(50)
        ],
        companies_hiring=[
            {
                "title": title_value,
                "company": company_name,
                "count_ads": int(count),
            }
            for (title_value, company_name), count in companies.most_common(200)
        ],
        selected={
            "title": title,
            "company": company,
            "role_family": role_family,
            "county": county,
            "sector": sector,
            "high_confidence_only": bool(high_confidence_only),
        },
        role_families=[
            {"role_family": value, "count_ads": int(count)}
            for value, count in role_families.most_common(40)
        ],
        seniority_buckets=[
            {"seniority": value, "count_ads": int(count)}
            for value, count in seniority_buckets.most_common(20)
        ],
        counties_hiring=[
            {"county": value, "count_ads": int(count)}
            for value, count in counties_hiring.most_common(30)
        ],
        sectors_hiring=[
            {"sector": value, "count_ads": int(count)}
            for value, count in sectors_hiring.most_common(30)
        ],
    )


def log_search_serving(
    db: Session,
    query: str,
    filters: dict,
    results: list[dict],
    mode: str = "standard",
    user_id: int | None = None,
    session_id: str | None = None,
) -> None:
    """Persist a SearchServingLog row for this search request (T-DS-911).

    Captures the candidate set, per-job scores, and context so the ranking
    trainer can build real training examples instead of using placeholders.
    """
    try:
        job_ids = [r["id"] for r in results if r.get("id")]
        scores = [
            float(r.get("similarity_score") or 0.0) / 100.0  # normalise to [0,1]
            for r in results
            if r.get("id")
        ]
        # DS-03: log the serve-time feature vectors used by ranking so training
        # uses logged values and not features rebuilt after the fact.
        user_context: dict[str, str] = {}
        if filters.get("location"):
            user_context["location"] = str(filters["location"])
        if filters.get("seniority"):
            user_context["seniority"] = str(filters["seniority"])
        feature_rows: dict[str, list[float]] = {}
        for result in results:
            result_id = result.get("id")
            if not result_id:
                continue
            try:
                vector = extract_ranking_features(result, query or "", user_context)
                feature_rows[str(result_id)] = [round(float(v), 6) for v in vector]
            except Exception:
                continue
        row = SearchServingLog(
            user_id=user_id,
            session_id=session_id,
            query=query or "",
            filters=filters,
            result_job_ids=job_ids,
            result_scores=scores,
            result_features=feature_rows,
            mode=mode,
        )
        db.add(row)
        db.commit()
    except Exception as exc:
        logger.warning("Failed to write SearchServingLog: %s", exc)
        db.rollback()


def search_by_degree(
    db: Session,
    degree: str,
    stmt,
    seniority,
    limit: int,
    offset: int,
    intent: Preferences | None = None,
    order=None,
):
    """Apply career terms to the same filtered query as ordinary searches."""
    career_suggestions = get_careers_for_degree(degree)
    if not career_suggestions:
        return []

    # Build conditions for career-relevant jobs
    title_conditions = []
    for career in career_suggestions:
        title_conditions.append(
            JobPost.title_raw.ilike(f"%{escape_like(career)}%", escape="\\")
        )
        title_conditions.append(
            TitleNorm.canonical_title.ilike(f"%{escape_like(career)}%", escape="\\")
        )

    conditions = [or_(*title_conditions)]

    # Preserve the degree search default unless the user chose a level.
    if not seniority:
        conditions.append(
            or_(
                JobPost.seniority.ilike("%entry%"),
                JobPost.seniority.ilike("%junior%"),
                JobPost.seniority.ilike("%graduate%"),
                JobPost.seniority.is_(None),
            )
        )

    stmt = stmt.where(*conditions)
    if order is None:
        order = intent.ordering() if intent else []
    rows = db.execute(
        stmt.order_by(*order, JobPost.first_seen.desc(), JobPost.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    from ..db.models import JobEntities

    ids = [job.id for job, *_ in rows]
    entities = (
        {
            e.job_id: e
            for e in db.scalars(select(JobEntities).where(JobEntities.job_id.in_(ids)))
        }
        if ids
        else {}
    )
    # DS-02: load stored salary rows once for all result cards.
    salary_market = salary_service.load_market_sample(db) if rows else None
    results = []
    for jp, org, loc, title_norm in rows:
        # Determine which career path this job matches
        matched_career = None
        for career in career_suggestions:
            if career.lower() in jp.title_raw.lower():
                matched_career = career
                break

        why_match = match_reason(
            jp, loc, intent or Preferences("", (), None), matched_career
        )

        results.append(
            {
                "id": jp.id,
                "title": jp.title_raw,
                "organization": org.name if org else "Unknown Company",
                "location": format_location(loc),
                "url": jp.url,
                "first_seen": jp.first_seen.isoformat()
                if getattr(jp, "first_seen", None)
                else None,
                **build_salary_fields(
                    jp,
                    loc,
                    role_family=title_norm.family if title_norm else None,
                    market=salary_market,
                ),
                "tenure": jp.tenure,
                "seniority": jp.seniority,
                "why_match": why_match,
                **link_fields(jp),
                "career_path": matched_career,
                "posted_at": publication_date(entities.get(jp.id)),
            }
        )

    return results


def generate_match_explanation(
    query: str,
    job_post: JobPost,
    title_norm: TitleNorm | None,
    similarity_score: float,
    entities: any = None,
) -> str:
    """Generate explanation for why a job matches the search"""

    explanations = []
    q = (query or "").lower()

    # Title match
    if q and q in (job_post.title_raw or "").lower():
        explanations.append("title matches search")

    # Entity/Skill match
    raw_skills = None
    if entities:
        if isinstance(entities, dict):
            raw_skills = entities.get("skills")
        else:
            raw_skills = getattr(entities, "skills", None)
    skills_lc = {s["value"].lower() for s in extract_entity_skills(raw_skills)}
    if q and skills_lc and q in skills_lc:
        explanations.append(f"requires {query} skill")

    # Normalized title match
    if title_norm and q and q in (title_norm.canonical_title or "").lower():
        explanations.append(f"major {title_norm.canonical_title} role")

    # Semantic similarity
    if similarity_score > 0.7:
        explanations.append(f"high semantic match ({similarity_score * 100:.0f}%)")
    elif similarity_score > 0.5:
        explanations.append(f"related concept ({similarity_score * 100:.0f}%)")

    if not explanations:
        explanations.append("general match")

    return "; ".join(explanations[:3])  # Limit to top 3 explanations


def extract_entity_skill_values(raw_skills: object) -> list[str]:
    """Extract normalized skill strings from JobEntities.skills payload."""
    return [str(item["value"]) for item in extract_entity_skills(raw_skills)]


def format_location(location: Location | None) -> str | None:
    """Format location information"""
    if not location:
        return None

    parts = []
    if location.city:
        parts.append(location.city)
    if location.region and location.region != location.city:
        parts.append(location.region)
    if location.country and location.country not in parts:
        parts.append(location.country)

    return ", ".join(parts) if parts else location.raw


def format_salary(
    min_sal: float | None, max_sal: float | None, currency: str | None
) -> str | None:
    """Format salary range"""
    if not min_sal and not max_sal:
        return None

    curr = currency or "KES"

    if min_sal and max_sal:
        return f"{curr} {min_sal:,.0f} - {max_sal:,.0f}"
    elif min_sal:
        return f"{curr} {min_sal:,.0f}+"
    elif max_sal:
        return f"Up to {curr} {max_sal:,.0f}"

    return None


def build_salary_fields(
    job_post: JobPost,
    location: Location | None,
    role_family: str | None = None,
    market=None,
) -> dict:
    salary_range = format_salary(
        job_post.salary_min,
        job_post.salary_max,
        job_post.currency,
    )
    if salary_range:
        return {
            "salary_range": salary_range,
            "salary_estimated": False,
            "salary_confidence": None,
            "salary_sample_size": None,
        }

    estimate = salary_service.estimate_salary_range(
        title=job_post.title_raw,
        seniority=job_post.seniority,
        location_text=format_location(location),
        currency=job_post.currency or "KES",
        role_family=role_family,
        market=market,
    )
    return {
        "salary_range": salary_service.format_salary_range(
            estimate["min"],
            estimate["max"],
            estimate["currency"],
        ),
        "salary_estimated": bool(estimate["estimated"]),
        "salary_confidence": float(estimate["confidence"]),
        "salary_sample_size": int(estimate["sample_size"]),
    }
