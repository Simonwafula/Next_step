from __future__ import annotations

from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db.models import JobPost
from ..ingestion.gov_quality import (
    has_non_job_head_signal,
    is_auth_url,
    is_document_url,
    is_generic_title,
    is_listing_or_archive_url,
    is_safe_public_url,
    is_social_or_share_url,
    is_spam_content,
    looks_like_job_advert,
    url_dedupe_key,
)

_HARD_REASONS = {
    "unsafe_url",
    "social_or_share",
    "auth_page",
    "listing_page",
    "spam_content",
    "non_job_signal",
    "generic_title",
    "duplicate_url",
}
_SOFT_REASONS = {"non_job_document", "no_job_signals"}


@lru_cache(maxsize=1)
def _configured_seed_keys() -> frozenset[str]:
    app_dir = Path(__file__).resolve().parents[1]
    paths = [
        app_dir / "ingestion" / "government_sources.yaml",
        app_dir / "ingestion" / "sources.yaml",
    ]
    keys: set[str] = set()
    for path in paths:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        for src in data.get("sources", []) or []:
            urls = list(src.get("list_urls") or [])
            if src.get("url"):
                urls.append(src.get("url"))
            for url in urls:
                if url:
                    keys.add(url_dedupe_key(str(url)))
    return frozenset(keys)


def _reason_non_job(
    job: JobPost, seed_keys: frozenset[str] | set[str] | None = None
) -> str | None:
    url = (job.url or "").strip()
    title = (job.title_raw or "").strip()
    description = (job.description_raw or "").strip()
    seeds = seed_keys if seed_keys is not None else _configured_seed_keys()

    if not url or not is_safe_public_url(url):
        return "unsafe_url"
    if is_social_or_share_url(url):
        return "social_or_share"
    if is_auth_url(url):
        return "auth_page"
    if is_listing_or_archive_url(url, seed_keys=seeds):
        return "listing_page"

    combined = f"{title} {url} {description}"
    if is_spam_content(combined):
        return "spam_content"
    if has_non_job_head_signal(title, url, description):
        return "non_job_signal"

    is_doc = bool(job.attachment_flag) or is_document_url(url)
    if is_generic_title(title):
        if is_doc:
            return (
                None
                if looks_like_job_advert(url, title, description, is_doc=True)
                else "non_job_document"
            )
        return "generic_title"

    if not looks_like_job_advert(url, title, description, is_doc=is_doc):
        return "non_job_document" if is_doc else "no_job_signals"
    return None


def _keep_rank(job: JobPost) -> tuple:
    description = (job.description_raw or "").strip()
    quality = float(job.quality_score) if job.quality_score is not None else 0.0
    return (
        0 if is_generic_title(job.title_raw) else 1,
        1 if job.quality_score is not None else 0,
        quality,
        min(len(description), 1000),
        -int(job.id or 0),
    )


def quarantine_government_nonjobs(
    db: Session,
    *,
    limit: int = 2000,
    dry_run: bool = True,
    max_quality_score: float = 0.5,
    seed_keys: frozenset[str] | set[str] | None = None,
) -> Dict[str, Any]:
    """Quarantine obvious non-job pages already ingested under gov_careers.

    Explicit violations (private/unsafe URLs, auth/share links, listing/seed
    pages, spam, non-job document signals, generic HTML titles, and duplicate
    URL variants) are removed regardless of quality score. Rows that only fail
    to show enough job-advert evidence are quarantined when their quality score
    is below ``max_quality_score`` (or missing).
    """

    # Normalize empty descriptions so quality snapshot and filters behave.
    if not dry_run:
        db.query(JobPost).filter(JobPost.source == "gov_careers").filter(
            JobPost.description_raw.is_not(None)
        ).filter(func.length(func.trim(JobPost.description_raw)) == 0).update(
            {JobPost.description_raw: None},
            synchronize_session=False,
        )

    q = (
        db.query(JobPost)
        .filter(JobPost.source == "gov_careers")
        .filter(JobPost.is_active.is_(True))
        .order_by(JobPost.id.asc())
    )
    jobs = q.limit(limit).all()
    seeds = seed_keys if seed_keys is not None else _configured_seed_keys()

    # Find the best row for each canonical URL variant group.
    groups: dict[str, list[JobPost]] = {}
    for job in jobs:
        raw_url = (job.url or "").strip()
        if not raw_url:
            continue
        groups.setdefault(url_dedupe_key(raw_url), []).append(job)
    keep_ids = {key: max(group, key=_keep_rank).id for key, group in groups.items()}

    reasons = Counter()
    quarantined_ids: list[int] = []
    soft_skipped_high_quality = 0

    for job in jobs:
        raw_url = (job.url or "").strip()
        if raw_url:
            key = url_dedupe_key(raw_url)
            if keep_ids.get(key) != job.id:
                reason = "duplicate_url"
            else:
                reason = _reason_non_job(job, seeds)
        else:
            reason = "unsafe_url"

        if not reason:
            continue
        if reason in _SOFT_REASONS:
            score = job.quality_score
            if score is not None and score >= max_quality_score:
                soft_skipped_high_quality += 1
                continue

        reasons[reason] += 1
        quarantined_ids.append(job.id)
        if not dry_run:
            job.is_active = False
            db.add(job)

    if not dry_run:
        db.commit()
    else:
        db.rollback()

    return {
        "status": "success",
        "dry_run": dry_run,
        "scanned": len(jobs),
        "quarantined": len(quarantined_ids),
        "reasons": dict(reasons),
        "sample_job_ids": quarantined_ids[:10],
        "max_quality_score": max_quality_score,
        "soft_skipped_high_quality": soft_skipped_high_quality,
        "hard_reasons": sorted(_HARD_REASONS),
        "soft_reasons": sorted(_SOFT_REASONS),
    }
