from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from sqlalchemy.orm import Session, joinedload

from ..db.database import get_db
from ..db.models import JobEntities, JobPost, JobSkill, Skill
from ..ingestion.runner import run_all_sources, run_government_sources
from ..normalization.titles import get_careers_for_degree, normalize_title
from ..services.auth_service import (
    get_current_user_optional,
    require_admin,
    require_subscription,
)
from ..services.lmi import (
    get_attachment_companies,
    get_market_trends,
    get_salary_insights,
    get_trending_skills,
    get_weekly_insights,
)
from ..services.guest_search import publication_date
from ..services.job_links import link_fields
from ..services.guided_search import (
    advance_transitions,
    explore_careers,
    match_roles,
)
from ..services.mvil_service import refresh_all_baselines
from ..services.post_ingestion_processing_service import process_job_posts
from ..services.processing_log_service import log_processing_event
from ..services.recommend import (
    get_salary_insights_for_transition,
    get_trending_transitions,
    transitions_for,
)
from ..services.scraper_service import scraper_service
from ..services.search import log_search_serving, search_jobs
from ..services.career_pathways_service import (
    CareerPathwayNotFoundError,
    career_pathways_service,
)
from .analytics_routes import router as analytics_router
from .session_cookie import resolve_session_id, set_session_cookie
from .assessment_routes import router as assessment_router
from .auth_routes import router as auth_router
from .payment_routes import router as payment_router
from .user_routes import router as user_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
api_router.include_router(user_router, prefix="/users", tags=["user-management"])
api_router.include_router(payment_router, prefix="/payments", tags=["payments"])
api_router.include_router(analytics_router, tags=["analytics"])
api_router.include_router(assessment_router, tags=["assessments"])


def _normalize_search_response(payload: object) -> dict:
    """Coerce `/api/search` responses into a canonical dict shape."""
    if isinstance(payload, list):
        results = payload
        response_payload = {"results": results}
    elif isinstance(payload, dict):
        response_payload = dict(payload)
        raw_results = response_payload.get("results")
        if raw_results is None:
            raw_results = response_payload.get("jobs")
        results = raw_results if isinstance(raw_results, list) else []
        response_payload["results"] = results
    else:
        results = []
        response_payload = {"results": results}

    response_payload["jobs"] = response_payload["results"]
    return response_payload


@api_router.get("/search")
def search(
    request: Request,
    response: Response,
    q: str = Query(
        "",
        max_length=500,
        description="Search query, job title, or 'I studied [degree]'",
    ),
    location: str | None = Query(None, max_length=500, description="Location filter"),
    seniority: str | None = Query(None, max_length=500, description="Seniority level"),
    title: str | None = Query(
        None, max_length=500, description="Selected title cluster filter"
    ),
    company: str | None = Query(
        None, max_length=500, description="Selected company filter"
    ),
    role_family: str | None = Query(
        None, max_length=500, description="Role family filter"
    ),
    county: str | None = Query(
        None, max_length=500, description="County/region filter"
    ),
    sector: str | None = Query(
        None, max_length=500, description="Organization sector filter"
    ),
    high_confidence_only: bool = Query(
        False,
        description="Return only high-confidence jobs",
    ),
    limit: int = Query(20, ge=1, le=50, description="Jobs page size"),
    offset: int = Query(0, ge=0, le=100000, description="Jobs page offset"),
    personalized: bool = Query(False, description="Enable personalized results"),
    mode: str | None = Query(None, max_length=500, description="Guided mode"),
    skills: str | None = Query(
        None, max_length=500, description="Comma-separated skills"
    ),
    education: str | None = Query(None, max_length=500, description="Education level"),
    current_role: str | None = Query(None, max_length=500, description="Current role"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_optional),
):
    """
    Enhanced job search with semantic matching and degree-to-career translation.
    Now supports personalized results for authenticated users.

    Examples:
    - "data analyst jobs Nairobi"
    - "I studied economics"
    - "statistician jobs"
    """
    profile = getattr(current_user, "profile", None) if personalized else None
    saved = getattr(profile, "skills", None)
    profile_skills = (
        {
            name.strip().lower()
            for name in saved
            if isinstance(name, str) and name.strip()
        }
        if isinstance(saved, dict)
        else set()
    )
    payload = search_jobs(
        db,
        q=q,
        location=location,
        seniority=seniority,
        title=title,
        company=company,
        role_family=role_family,
        county=county,
        sector=sector,
        high_confidence_only=high_confidence_only,
        limit=limit,
        offset=offset,
        profile_skills=profile_skills,
    )

    response_payload = _normalize_search_response(payload)
    search_results = response_payload["results"]
    current_user_id = getattr(current_user, "id", None) if current_user else None

    # DS-13: share one visitor session id between search logs and apply events.
    session_id, is_new_session = resolve_session_id(request)
    if is_new_session:
        set_session_cookie(response, session_id)

    # T-DS-911: log serve-time features for ranking trainer
    log_search_serving(
        db,
        query=q,
        filters={
            "location": location,
            "seniority": seniority,
            "title": title,
            "company": company,
            "role_family": role_family,
            "county": county,
            "sector": sector,
        },
        results=search_results,
        mode=mode or "standard",
        user_id=current_user_id,
        session_id=session_id,
    )

    if current_user and personalized:
        response_payload = {
            **response_payload,
            "personalized": bool(profile_skills),
            "user_profile_used": bool(profile_skills),
            "total": int(response_payload.get("total") or len(search_results)),
        }

    if not mode:
        return response_payload

    normalized_mode = mode.strip().lower()
    if normalized_mode not in {"explore", "match", "advance"}:
        return {
            **response_payload,
            "guided_results": None,
            "mode": None,
            "mode_error": "Invalid guided mode",
        }

    if not current_user:
        return {
            **response_payload,
            "guided_results": None,
            "mode": None,
            "mode_error": "Authentication required for guided search",
        }

    parsed_skills = []
    if skills:
        parsed_skills = [value.strip() for value in skills.split(",") if value.strip()]

    profile = getattr(current_user, "profile", None)
    profile_skills_dict = profile.skills if profile and profile.skills else {}
    if not parsed_skills and isinstance(profile_skills_dict, dict):
        parsed_skills = list(profile_skills_dict.keys())

    profile_education = profile.education if profile else None
    profile_current_role = profile.current_role if profile else None

    if normalized_mode == "explore":
        guided_payload = explore_careers(db, query=q, limit=10)
    elif normalized_mode == "match":
        guided_payload = match_roles(
            db,
            query=q,
            user_skills=parsed_skills,
            education=education or profile_education,
            limit=10,
        )
    else:
        effective_current_role = current_role or profile_current_role or q
        guided_payload = advance_transitions(
            db,
            current_role=effective_current_role,
            user_skills=parsed_skills,
            limit=10,
        )

    return {
        **response_payload,
        "guided_results": guided_payload.get("guided_results"),
        "mode": normalized_mode,
        "mode_error": None,
    }


@api_router.get("/jobs/{job_id}")
def job_detail(
    job_id: int = Path(ge=1, le=2147483647),
    db: Session = Depends(get_db),
):
    """Public job detail page data. No auth required (crawlable for SEO)."""
    job = (
        db.query(JobPost)
        .options(
            joinedload(JobPost.organization),
            joinedload(JobPost.location),
            joinedload(JobPost.title_norm),
        )
        .filter(JobPost.id == job_id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    entity = db.query(JobEntities).filter(JobEntities.job_id == job_id).first()
    links = link_fields(job)
    data = (entity.entities or {}).get("vacancy", {}) if entity else {}
    metadata = data.get("metadata") or {}
    sections = data.get("sections") or {}

    skill_rows = (
        db.query(Skill.name, JobSkill.confidence)
        .join(JobSkill, JobSkill.skill_id == Skill.id)
        .filter(JobSkill.job_post_id == job_id)
        .all()
    )
    skills = [
        {"name": name, "confidence": round(confidence or 0.5, 2)}
        for name, confidence in skill_rows
    ]

    return {
        "id": job.id,
        "title": job.title_raw,
        "source": job.source,
        "url": job.url,
        "source_url": links["source_url"],
        "application_url": links["application_url"],
        "apply_url": links["apply_url"],
        "action": links["action"],
        "publisher_expired": job.expiry_observed_at is not None,
        "listing_redirected": job.directory_observed_at is not None
        and not links["action"],
        "posted_at": publication_date(entity),
        "closing_date": metadata.get("closing_date", {}).get("value"),
        "safety_notice": metadata.get("safety_notice", {}).get("value"),
        "experience_years": (entity.experience or {}).get("value")
        if entity and sections
        else None,
        "sections": {
            name: [item["value"] for item in sections[name]]
            for name in ("overview", "duties", "required", "skills", "preferred")
            if sections.get(name)
        },
        "first_seen": job.first_seen.isoformat() if job.first_seen else None,
        "last_seen": job.last_seen.isoformat() if job.last_seen else None,
        "repost_count": job.repost_count,
        "organization": (
            {
                "name": job.organization.name,
                "sector": job.organization.sector,
                "verified": job.organization.verified,
            }
            if job.organization
            else None
        ),
        "location": (
            {
                "city": job.location.city,
                "region": job.location.region,
                "country": job.location.country,
                "raw": job.location.raw,
            }
            if job.location
            else None
        ),
        "title_norm": (
            {
                "family": job.title_norm.family,
                "canonical_title": job.title_norm.canonical_title,
            }
            if job.title_norm
            else None
        ),
        "tenure": job.tenure,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "currency": job.currency,
        "seniority": job.seniority,
        "description": job.description_clean
        if sections
        else job.description_clean or job.description_raw,
        "description_raw": job.description_raw,
        "requirements": job.requirements_raw,
        "education": job.education,
        "quality_score": job.quality_score,
        "is_active": job.is_active,
        "skills": skills,
    }


@api_router.get("/translate-title")
def translate_title(
    title: str = Query(..., description="Job title to normalize"),
):
    """
    Translate messy job titles into standard career families.

    Example: "data ninja" → Data Analyst (Data Analytics family)
    """
    family, canonical = normalize_title(title)
    return {
        "original_title": title,
        "normalized_family": family.replace("_", " ").title(),
        "canonical_title": canonical,
        "explanation": f"Mapped '{title}' to {family.replace('_', ' ')} family as '{canonical}'",
    }


@api_router.get("/careers-for-degree")
def careers_for_degree(
    degree: str = Query(..., description="Degree or field of study"),
):
    """
    Get relevant career paths for a given degree.

    Example: "economics" → [Data Analyst, Financial Analyst, Policy Analyst, ...]
    """
    careers = get_careers_for_degree(degree)
    return {
        "degree": degree,
        "relevant_careers": careers,
        "explanation": f"Based on {degree} background, these roles match your skills and knowledge",
    }


@api_router.get("/guided/explore")
def guided_explore(
    q: str | None = Query(None, description="Role query"),
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    del location
    return explore_careers(db, query=q, limit=10)


@api_router.get("/guided/match")
def guided_match(
    q: str | None = Query(None, description="Role query"),
    skills: str | None = Query(None, description="Comma-separated skills"),
    education: str | None = Query(None, description="Education level"),
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_optional),
):
    del location

    provided_skills = []
    if skills:
        provided_skills = [
            value.strip() for value in skills.split(",") if value.strip()
        ]

    profile_education = None
    if current_user and getattr(current_user, "profile", None):
        profile_skills_dict = current_user.profile.skills or {}
        if not provided_skills and isinstance(profile_skills_dict, dict):
            provided_skills = list(profile_skills_dict.keys())
        profile_education = current_user.profile.education

    return match_roles(
        db,
        query=q,
        user_skills=provided_skills,
        education=education or profile_education,
        limit=10,
    )


@api_router.get("/guided/advance")
def guided_advance(
    current_role: str = Query(..., description="Current role"),
    skills: str | None = Query(None, description="Comma-separated skills"),
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    del location
    parsed_skills = []
    if skills:
        parsed_skills = [value.strip() for value in skills.split(",") if value.strip()]

    return advance_transitions(
        db,
        current_role=current_role,
        user_skills=parsed_skills,
        limit=10,
    )


@api_router.get("/recommend", response_model=list[dict])
def recommend(
    current: str = Query(..., description="Current role or background"),
    db: Session = Depends(get_db),
):
    """
    Get career transition recommendations with real skill gap analysis.

    Returns overlap percentage and up to 3 missing skills for each transition.
    """
    recs = transitions_for(db, current)
    return recs


@api_router.get("/career-pathways/{role_slug}")
def get_career_pathway(
    role_slug: str,
    _current_user=Depends(require_subscription("professional")),
    db: Session = Depends(get_db),
):
    """Get a career roadmap for a supported role slug."""
    try:
        return career_pathways_service.get_pathway(role_slug, db)
    except CareerPathwayNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@api_router.get("/trending-transitions")
def trending_transitions(
    days: int = Query(30, ge=1, le=365, description="Days to analyze"),
    db: Session = Depends(get_db),
):
    """Get trending career transitions based on recent job market activity."""
    trends = get_trending_transitions(db, days=days)
    return {"period": f"Past {days} days", "trending_roles": trends}


@api_router.get("/transition-salary")
def transition_salary(
    target_role: str = Query(..., description="Target role for transition"),
    db: Session = Depends(get_db),
):
    """Get salary insights for a specific career transition target."""
    insights = get_salary_insights_for_transition(db, target_role)
    return {"target_role": target_role, "salary_insights": insights}


@api_router.get("/lmi/weekly-insights")
def weekly_insights(
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    """
    Get weekly labour market insights including:
    - Top hiring companies
    - Postings by role family
    - Median salary data
    - Tenure mix (FT/contract/internship)
    - Trending skills
    """
    insights = get_weekly_insights(db, location=location)
    return insights


@api_router.get("/lmi/market-trends")
def market_trends(
    days: int = Query(30, ge=1, le=365, description="Days to analyze"),
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    """
    Get market trends over specified period including:
    - Daily posting counts
    - Growth rates
    - Role family trends
    - Market temperature assessment
    """
    trends = get_market_trends(db, days=days, location=location)
    return trends


@api_router.get("/lmi/salary-insights")
def salary_insights(
    role_family: str | None = Query(None, description="Role family filter"),
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    """
    Get salary insights by role family and location including:
    - Percentile breakdowns (25th, 50th, 75th)
    - Salary by role family
    - Data coverage transparency
    """
    insights = get_salary_insights(db, role_family=role_family, location=location)
    return insights


@api_router.get("/lmi/trending-skills")
def trending_skills(
    days: int = Query(7, ge=1, le=365, description="Days to analyze"),
    db: Session = Depends(get_db),
):
    """Get trending skills with week-over-week growth rates."""
    skills = get_trending_skills(db, days=days)
    return {"period": f"Past {days} days", "trending_skills": skills}


@api_router.get("/lmi/coverage-stats")
def coverage_stats(db: Session = Depends(get_db)):
    """Get data coverage statistics for transparency."""
    from sqlalchemy import func, select

    from ..db.models import JobPost, JobSkill

    total_posts = db.execute(select(func.count(JobPost.id))).scalar() or 0
    posts_with_salary = (
        db.execute(
            select(func.count(JobPost.id)).where(JobPost.salary_min.is_not(None))
        ).scalar()
        or 0
    )
    posts_with_skills = (
        db.execute(
            select(func.count(JobPost.id.distinct())).join_from(JobPost, JobSkill)
        ).scalar()
        or 0
    )

    return {
        "total_job_postings": total_posts,
        "salary_data_coverage": {
            "count": posts_with_salary,
            "percentage": round(posts_with_salary / total_posts * 100, 1)
            if total_posts > 0
            else 0,
        },
        "skills_data_coverage": {
            "count": posts_with_skills,
            "percentage": round(posts_with_skills / total_posts * 100, 1)
            if total_posts > 0
            else 0,
        },
        "note": "Coverage percentages show how much of our data includes salary/skills information",
    }


@api_router.get("/attachments")
def attachments(
    location: str | None = Query(None, description="Location filter"),
    db: Session = Depends(get_db),
):
    """
    Get companies that accept interns/attachments including:
    - Company details and sectors
    - Role types available
    - Application advice
    - Intake timing information
    """
    companies = get_attachment_companies(db, location=location)
    return companies


@api_router.get("/graduate-programs")
def graduate_programs(
    location: str | None = Query(None, description="Location filter"),
    sector: str | None = Query(None, description="Sector filter"),
    db: Session = Depends(get_db),
):
    """Get graduate trainee programs and entry-level opportunities."""
    from sqlalchemy import and_, or_, select

    from ..db.models import JobPost, Location, Organization

    conditions = [
        JobPost.available_to_seekers(),
        or_(
            JobPost.seniority.ilike("%graduate%"),
            JobPost.seniority.ilike("%entry%"),
            JobPost.seniority.ilike("%trainee%"),
            JobPost.title_raw.ilike("%graduate%"),
            JobPost.title_raw.ilike("%trainee%"),
        ),
    ]

    if location:
        conditions.append(
            or_(
                Location.city.ilike(f"%{location}%"),
                Location.region.ilike(f"%{location}%"),
                Location.country.ilike(f"%{location}%"),
            )
        )

    if sector:
        conditions.append(Organization.sector.ilike(f"%{sector}%"))

    stmt = (
        select(JobPost, Organization, Location)
        .join(Organization, Organization.id == JobPost.org_id, isouter=True)
        .join(Location, Location.id == JobPost.location_id, isouter=True)
        .where(and_(*conditions))
        .limit(50)
    )

    programs = db.execute(stmt).all()

    return {
        "location": location or "All locations",
        "sector": sector or "All sectors",
        "graduate_programs": [
            {
                "title": job.title_raw,
                "company": org.name if org else "Unknown",
                "sector": org.sector if org else None,
                "location": f"{loc.city}, {loc.country}"
                if loc and loc.city
                else (loc.raw if loc else None),
                "url": job.url,
                "seniority": job.seniority,
                "program_type": "Graduate Trainee"
                if "trainee" in job.title_raw.lower()
                else "Entry Level",
            }
            for job, org, loc in programs
        ],
        "total_programs": len(programs),
        "application_advice": "Apply early for graduate programs as they often have specific intake periods",
    }


@api_router.get("/scrapers/status")
async def scraper_status(_admin=Depends(require_admin())):
    """Get status of scrapers and database."""
    return await scraper_service.get_scraper_status()


@api_router.post("/scrapers/run/{site_name}")
async def run_scraper(
    site_name: str,
    _admin=Depends(require_admin()),
    process_jobs: bool = Query(
        True, description="Process scraper output into job processor"
    ),
    include_recent_jobs: bool = Query(
        False, description="Include recent ingested jobs in the response"
    ),
    recent_jobs_limit: int = Query(
        10,
        ge=1,
        le=50,
        description="Number of recent jobs to return when requested",
    ),
):
    """Run scraper for a specific site."""
    return await scraper_service.run_scraper_for_site(
        site_name,
        process_jobs=process_jobs,
        include_recent_jobs=include_recent_jobs,
        recent_jobs_limit=recent_jobs_limit,
    )


@api_router.post("/scrapers/run-all")
async def run_all_scrapers(
    _admin=Depends(require_admin()),
    process_jobs: bool = Query(
        True, description="Process scraper output into job processor"
    ),
    include_recent_jobs: bool = Query(
        False, description="Include recent ingested jobs in the response"
    ),
    recent_jobs_limit: int = Query(
        10,
        ge=1,
        le=50,
        description="Number of recent jobs to return when requested",
    ),
):
    """Run scrapers for all configured sites."""
    return await scraper_service.run_all_scrapers(
        process_jobs=process_jobs,
        include_recent_jobs=include_recent_jobs,
        recent_jobs_limit=recent_jobs_limit,
    )


@api_router.post("/scrapers/migrate")
async def migrate_sqlite_to_postgres(_admin=Depends(require_admin())):
    """Migrate data from SQLite to PostgreSQL."""
    return await scraper_service.migrate_sqlite_to_postgres()


@api_router.get("/scrapers/recent-jobs")
async def get_recent_jobs(
    _admin=Depends(require_admin()),
    limit: int = Query(10, description="Number of recent jobs to return"),
):
    """Get recent jobs from the database."""
    return await scraper_service.get_recent_jobs(limit)


@api_router.post("/admin/ingest")
def admin_ingest(
    process_after: bool = Query(
        True, description="Run deterministic post-processing after ingestion"
    ),
    process_limit: int = Query(500, ge=1, le=5000),
    db: Session = Depends(get_db),
    current_user=Depends(require_admin()),
):
    """Run job ingestion from all configured sources."""
    started_at = datetime.utcnow()
    try:
        ingest_report = run_all_sources(db, detailed=True)
        count = int(ingest_report.get("ingested") or 0)
        processing_result = None
        if process_after:
            processing_result = process_job_posts(
                db,
                source=None,
                limit=process_limit,
                only_unprocessed=True,
                dry_run=False,
            )
        duration = (datetime.utcnow() - started_at).total_seconds()
        log_processing_event(
            db,
            process_type="ingest_all",
            status=ingest_report.get("status", "success"),
            message=f"Ingestion completed with status={ingest_report.get('status')}",
            details={
                "sources_ingested": count,
                "ingestion": ingest_report,
                "post_process": processing_result,
                "duration_seconds": round(duration, 2),
                "triggered_by": current_user.email,
            },
        )
        return {
            "ingested": count,
            "ingestion": ingest_report,
            "post_process": processing_result,
        }
    except Exception as exc:
        log_processing_event(
            db,
            process_type="ingest_all",
            status="error",
            message=str(exc),
            details={"triggered_by": current_user.email},
        )
        raise


@api_router.post("/admin/mvil/refresh")
def admin_refresh_mvil(
    db: Session = Depends(get_db),
    current_user=Depends(require_admin()),
):
    """Refresh MVIL role baselines on demand."""
    started_at = datetime.utcnow()

    try:
        summary = refresh_all_baselines(db)
        duration = (datetime.utcnow() - started_at).total_seconds()
        payload = {
            **summary,
            "duration_s": round(duration, 3),
            "triggered_by": current_user.email,
        }
        log_processing_event(
            db,
            process_type="mvil_baselines_refresh",
            status="success",
            message="MVIL baseline refresh completed",
            details=payload,
        )
        return summary
    except Exception as exc:
        log_processing_event(
            db,
            process_type="mvil_baselines_refresh",
            status="error",
            message=str(exc),
            details={"triggered_by": current_user.email},
        )
        raise


@api_router.post("/admin/ingest/government")
def admin_ingest_government(
    process_after: bool = Query(
        True, description="Run deterministic post-processing after ingestion"
    ),
    process_limit: int = Query(1000, ge=1, le=5000),
    db: Session = Depends(get_db),
    current_user=Depends(require_admin()),
):
    """Run job ingestion from government sources only."""
    started_at = datetime.utcnow()
    try:
        ingest_report = run_government_sources(db, detailed=True)
        count = int(ingest_report.get("ingested") or 0)
        processing_result = None
        if process_after:
            processing_result = process_job_posts(
                db,
                source="gov_careers",
                limit=process_limit,
                only_unprocessed=True,
                dry_run=False,
            )
        duration = (datetime.utcnow() - started_at).total_seconds()
        log_processing_event(
            db,
            process_type="ingest_government",
            status=ingest_report.get("status", "success"),
            message=(
                "Government ingestion completed with status="
                f"{ingest_report.get('status')}"
            ),
            details={
                "sources_ingested": count,
                "ingestion": ingest_report,
                "post_process": processing_result,
                "duration_seconds": round(duration, 2),
                "triggered_by": current_user.email,
            },
        )
        return {
            "ingested": count,
            "ingestion": ingest_report,
            "post_process": processing_result,
        }
    except Exception as exc:
        log_processing_event(
            db,
            process_type="ingest_government",
            status="error",
            message=str(exc),
            details={"triggered_by": current_user.email},
        )
        raise
