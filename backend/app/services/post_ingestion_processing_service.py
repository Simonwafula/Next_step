from __future__ import annotations

from collections import Counter
from datetime import datetime
import logging
from typing import Any, Dict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import (
    JobEntities,
    JobPost,
    JobSkill,
    Location,
    Organization,
    TitleNorm,
)
from ..db.upsert import upsert_skill
from ..normalization.companies import is_placeholder_company_name
from ..normalization.entities import extract_job_entities
from ..normalization.extractors import (
    classify_seniority_detailed,
    extract_education_detailed,
    extract_experience_years_detailed,
    extract_task_statements,
)
from ..normalization.locations import normalize_location
from ..normalization.skills import extract_skills_detailed
from ..normalization.text_segmentation import clean_description
from ..normalization.vacancy import CRITERIA, split_vacancy
from ..normalization.titles import normalize_title
from .processing_quality import calculate_quality_score, is_generic_title

logger = logging.getLogger(__name__)


def _clean_text(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = " ".join(str(text).split()).strip()
    return cleaned or None


def _get_or_create_title_norm(
    db: Session, family: str, canonical_title: str
) -> int | None:
    if not family or not canonical_title:
        return None
    # TitleNorm columns are constrained (String(120)); clamp to avoid runtime
    # failures when upstream sources produce very long titles/snippets.
    family = str(family)[:120]
    canonical_title = str(canonical_title)[:120]
    existing = (
        db.query(TitleNorm)
        .filter(
            TitleNorm.family == family,
            TitleNorm.canonical_title == canonical_title,
        )
        .one_or_none()
    )
    if existing:
        return existing.id
    tn = TitleNorm(family=family, canonical_title=canonical_title, aliases={})
    db.add(tn)
    db.flush()
    return tn.id


def _upsert_job_entities(
    db: Session,
    job_id: int,
    payload: Dict[str, Any],
) -> None:
    existing = db.query(JobEntities).filter(JobEntities.job_id == job_id).one_or_none()
    if existing:
        # Keep publication metadata provided by the connector during reprocessing.
        previous = existing.entities or {}
        if previous.get("published_at"):
            payload.pop("published_at", None)
        existing.entities = {**previous, **payload}
        existing.skills = payload.get("skills", []) or []
        existing.education = payload.get("education", {}) or {}
        existing.experience = payload.get("experience", {}) or {}
        db.add(existing)
        return

    je = JobEntities(
        job_id=job_id,
        entities=payload,
        skills=payload.get("skills", []) or [],
        tools=[],
        education=payload.get("education", {}) or {},
        experience=payload.get("experience", {}) or {},
    )
    db.add(je)


def _get_or_create_org_id(db: Session, name: str, cache: dict[str, int]) -> int | None:
    key = name.lower()
    if key in cache:
        return cache[key]
    org = (
        db.query(Organization)
        .filter(func.lower(Organization.name) == key)
        .order_by(Organization.id)
        .first()
    )
    if not org:
        org = Organization(name=name[:255], verified=False)
        db.add(org)
        db.flush()
        known = cache.get("__known_names__")
        if isinstance(known, list):
            known.append(org.name)
    cache[key] = org.id
    return org.id


def _get_or_create_location_id(
    db: Session, raw: str, cache: dict[str, int]
) -> int | None:
    city, region, country = normalize_location(raw)
    key = f"{city}|{region}|{country}"
    if key in cache:
        return cache[key]
    loc = (
        db.query(Location)
        .filter(
            Location.city == city,
            Location.region == region,
            Location.country == country,
        )
        .order_by(Location.id)
        .first()
    )
    if not loc:
        loc = Location(raw=raw, city=city, region=region, country=country)
        db.add(loc)
        db.flush()
    cache[key] = loc.id
    return loc.id


def _known_org_names(db: Session, org_cache: dict[str, int]) -> list[str]:
    names = org_cache.get("__known_names__")
    if names is None:
        names = [n for (n,) in db.query(Organization.name).all() if n]
        org_cache["__known_names__"] = names  # type: ignore[assignment]
    return names  # type: ignore[return-value]


def _org_needs_replacement(db: Session, job: JobPost) -> bool:
    """True when the current employer link is an unverified placeholder."""
    if job.org_id is None:
        return True
    org = db.get(Organization, job.org_id)
    return bool(
        org is not None and not org.verified and is_placeholder_company_name(org.name)
    )


def _location_needs_replacement(db: Session, job: JobPost) -> bool:
    """True when the current location row carries no usable place data."""
    if job.location_id is None:
        return True
    loc = db.get(Location, job.location_id)
    if loc is None:
        return True
    return not any((loc.raw, loc.city, loc.region, loc.country))


def link_org_and_location(
    db: Session,
    job: JobPost,
    org_cache: dict[str, int],
    loc_cache: dict[str, int],
    *,
    replace_placeholders: bool = False,
) -> tuple[bool, bool, Dict[str, Any] | None, Dict[str, Any] | None]:
    """Fill a missing (or placeholder) org/location from the job's own text.

    Company sources, in order: "<role> at <company>" titles, titles that start
    with a known organization, spaCy NER on company-first roundup titles
    (AUD-22), then labelled/suffix lines in the description (AUD-26).
    Existing links are never overwritten. With ``replace_placeholders``, an
    unverified placeholder employer ("Unknown") or an empty location row may be
    replaced. Returns (org_linked, location_linked, company_entity,
    location_entity).
    """
    org_linked = loc_linked = False
    company, place = extract_job_entities(
        job.title_raw,
        job.description_raw,
        known_orgs=_known_org_names(db, org_cache),
    )

    if company and (replace_placeholders or job.org_id is None):
        if _org_needs_replacement(db, job):
            org_id = _get_or_create_org_id(db, company["value"], org_cache)
            if org_id and org_id != job.org_id:
                job.org_id = org_id
                org_linked = True

    if place and (replace_placeholders or job.location_id is None):
        if _location_needs_replacement(db, job):
            loc_id = _get_or_create_location_id(db, place["value"], loc_cache)
            if loc_id and loc_id != job.location_id:
                job.location_id = loc_id
                loc_linked = True

    return org_linked, loc_linked, company, place


def backfill_org_location(
    db: Session, *, limit: int = 5000, dry_run: bool = True
) -> Dict[str, Any]:
    """Link existing job posts that lack an organization or location.

    Defaults to a dry run so operators can review counts before writing.
    """
    jobs = (
        db.query(JobPost)
        .filter((JobPost.org_id.is_(None)) | (JobPost.location_id.is_(None)))
        .order_by(JobPost.first_seen.desc())
        .limit(limit)
        .all()
    )
    org_cache: dict[str, int] = {}
    loc_cache: dict[str, int] = {}
    orgs = locs = 0
    for job in jobs:
        org_linked, loc_linked, _company, _place = link_org_and_location(
            db,
            job,
            org_cache,
            loc_cache,
            replace_placeholders=True,
        )
        orgs += int(org_linked)
        locs += int(loc_linked)
    result = {
        "scanned": len(jobs),
        "orgs_linked": orgs,
        "locations_linked": locs,
        "dry_run": dry_run,
    }
    if dry_run:
        db.rollback()
    else:
        db.commit()
    return result


def _process_single_job(
    db: Session,
    job: JobPost,
    *,
    now: datetime,
    skill_cache: dict[str, int],
    org_cache: dict[str, int],
    loc_cache: dict[str, int],
) -> Dict[str, Any]:
    """Process one job row without committing (caller owns the transaction)."""
    title_norm_updated = 0
    skills_upserted = 0
    job_skills_created = 0

    title_raw = _clean_text(job.title_raw) or job.title_raw
    desc_raw = clean_description(job.description_raw)

    family, canonical = normalize_title(title_raw or "")
    tn_id = _get_or_create_title_norm(db, family, canonical)
    if tn_id and job.title_norm_id != tn_id:
        job.title_norm_id = tn_id
        title_norm_updated = 1

    org_linked, loc_linked, company_entity, location_entity = link_org_and_location(
        db, job, org_cache, loc_cache, replace_placeholders=True
    )

    vacancy = split_vacancy(job.description_raw or "")
    role_text = criteria = desc_raw or ""
    if vacancy:
        role_text = vacancy.masked("overview", "duties", *CRITERIA)
        criteria = vacancy.masked("required", "skills")
        desc_raw = vacancy.text("overview", "duties")
        if not (job.requirements_raw or "").strip():
            job.requirements_raw = vacancy.requirements() or None
        if not job.tenure and "tenure" in vacancy.metadata:
            job.tenure = vacancy.metadata["tenure"]["value"]

    skills_detailed = extract_skills_detailed(role_text)
    skills_sorted = sorted(
        skills_detailed.values(),
        key=lambda x: x.get("confidence", 0.0),
        reverse=True,
    )

    edu_d = extract_education_detailed(criteria)
    exp_d = extract_experience_years_detailed(criteria)
    if vacancy and not exp_d and (exp := vacancy.metadata.get("experience")):
        exp_d = extract_experience_years_detailed(" " * exp["start"] + exp["value"])
    seniority_d = classify_seniority_detailed(
        title_raw or "", exp_d["value"] if exp_d else None
    )
    tasks_d = (
        vacancy.groups.get("duties", [])
        if vacancy
        else extract_task_statements(job.description_raw or "")
    )

    existing_skill_ids = set()
    if job.id:
        existing_skill_ids = {
            row[0]
            for row in db.execute(
                select(JobSkill.skill_id).where(JobSkill.job_post_id == job.id)
            ).all()
        }

    for sd in skills_sorted:
        name = str(sd.get("value") or "").strip()
        if not name:
            continue
        if name in skill_cache:
            sid = skill_cache[name]
        else:
            sid = upsert_skill(db, name, commit=False)
            if sid:
                skill_cache[name] = sid
                skills_upserted += 1

        if not sid or sid in existing_skill_ids:
            continue

        js = JobSkill(
            job_post_id=job.id,
            skill_id=sid,
            confidence=float(sd.get("confidence") or 0.5),
        )
        db.add(js)
        existing_skill_ids.add(sid)
        job_skills_created += 1

    job.description_clean = desc_raw
    if edu_d and edu_d.get("value"):
        job.education = str(edu_d["value"])
    if seniority_d and seniority_d.get("value"):
        job.seniority = str(seniority_d["value"])

    qscore = calculate_quality_score(
        title=title_raw,
        description=desc_raw,
        org_id=job.org_id,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        skills_count=len(skills_sorted),
    )
    job.quality_score = qscore

    reasons = Counter()
    if not desc_raw:
        reasons["missing_description"] += 1
    if is_generic_title(title_raw):
        reasons["generic_title"] += 1
    if len(skills_sorted) == 0:
        reasons["no_skills"] += 1

    entities_payload: Dict[str, Any] = {
        "skills": skills_sorted[:50],
        "education": edu_d or {},
        "experience": exp_d or {},
        "seniority": seniority_d or {},
        "tasks": tasks_d[:30],
        "entities": {"organization": company_entity, "location": location_entity},
        "processed_at": now.isoformat(),
        "source": "post_ingestion_processing_service",
    }
    entities_payload["vacancy"] = {}
    if vacancy:
        entities_payload["vacancy"] = {
            "sections": vacancy.groups,
            "metadata": vacancy.metadata,
        }
        if date := vacancy.metadata.get("published_at"):
            entities_payload["published_at"] = date["value"]
    _upsert_job_entities(db, job.id, entities_payload)

    job.processed_at = now
    db.add(job)
    return {
        "title_norm_updated": title_norm_updated,
        "skills_upserted": skills_upserted,
        "job_skills_created": job_skills_created,
        "orgs_linked": int(org_linked),
        "locations_linked": int(loc_linked),
        "quality_score": qscore,
        "reasons": reasons,
    }


def process_job_posts(
    db: Session,
    *,
    source: str | None = None,
    limit: int = 500,
    only_unprocessed: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Post-ingestion processing for any `job_post` rows.

    Does not fetch remote content; it only processes what's already in DB.
    This makes it safe and deterministic and gives clear visibility into
    which sources are failing to provide enough text for extraction.

    Each job is wrapped in a savepoint. A malformed job is counted and logged
    in ``failures`` without rolling back the other successful jobs in the
    batch; the returned status is ``degraded`` for partial failures and
    ``error`` when every selected job failed.
    """
    started_at = datetime.utcnow()

    q = db.query(JobPost)
    if source:
        q = q.filter(JobPost.source == source)
    if only_unprocessed:
        q = q.filter(JobPost.processed_at.is_(None))

    jobs = q.order_by(JobPost.first_seen.desc()).limit(limit).all()

    processed = 0
    failed = 0
    title_normed = 0
    skills_upserted = 0
    jobskills_created = 0
    quality_scores: list[float] = []
    reasons: Counter = Counter()
    failures: list[dict[str, Any]] = []

    # Cache Skill.name -> id during a run to avoid repeated lookups.
    skill_cache: dict[str, int] = {}
    org_cache: dict[str, int] = {}
    loc_cache: dict[str, int] = {}
    orgs_linked = 0
    locations_linked = 0

    now = datetime.utcnow()
    for job in jobs:
        job_id = job.id
        try:
            with db.begin_nested():
                outcome = _process_single_job(
                    db,
                    job,
                    now=now,
                    skill_cache=skill_cache,
                    org_cache=org_cache,
                    loc_cache=loc_cache,
                )
                # Surface deferred/constraint errors inside this job's savepoint.
                db.flush()
        except Exception as exc:
            failed += 1
            error = f"{type(exc).__name__}: {exc}"
            if len(failures) < 20:
                failures.append({"job_id": job_id, "error": error})
            logger.warning(
                "Post-ingestion processing failed for job %s: %s", job_id, exc
            )
            # Any cached ids may refer to rows rolled back with this savepoint.
            skill_cache.clear()
            org_cache.clear()
            loc_cache.clear()
            continue

        processed += 1
        title_normed += int(outcome.get("title_norm_updated") or 0)
        skills_upserted += int(outcome.get("skills_upserted") or 0)
        jobskills_created += int(outcome.get("job_skills_created") or 0)
        orgs_linked += int(outcome.get("orgs_linked") or 0)
        locations_linked += int(outcome.get("locations_linked") or 0)
        quality_scores.append(float(outcome.get("quality_score") or 0.0))
        reasons.update(outcome.get("reasons") or {})

    if failed and processed:
        status = "degraded"
    elif failed:
        status = "error"
    else:
        status = "success"

    duration_s = (datetime.utcnow() - started_at).total_seconds()
    result = {
        "status": status,
        "source": source,
        "processed": processed,
        "failed": failed,
        "failures": failures,
        "selected": len(jobs),
        "limit": limit,
        "only_unprocessed": only_unprocessed,
        "dry_run": dry_run,
        "title_norm_updated": title_normed,
        "skills_upserted": skills_upserted,
        "job_skills_created": jobskills_created,
        "orgs_linked": orgs_linked,
        "locations_linked": locations_linked,
        "quality": {
            "avg": round(sum(quality_scores) / len(quality_scores), 4)
            if quality_scores
            else 0.0,
            "min": min(quality_scores) if quality_scores else 0.0,
            "max": max(quality_scores) if quality_scores else 0.0,
        },
        "flags": dict(reasons),
        "duration_seconds": round(duration_s, 2),
    }

    if dry_run:
        db.rollback()
        return result

    db.commit()
    return result
