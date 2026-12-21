# Generic RSS/Atom ingest (for boards exposing feeds)
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx
import re

from sqlalchemy.orm import Session

from ...db.models import JobEntities, JobPost, Organization
from ..telemetry import record_response
from ...normalization.companies import normalize_company_name


def ingest_rss(db: Session, **src) -> int:
    url = src.get("url")
    org_name = src.get("org")
    if not url:
        return 0

    resp = httpx.get(url, timeout=30)
    record_response(resp, page=True, url=url)
    xml = resp.text

    # super-simple parse (you should switch to feedparser later)
    items = re.findall(r"<item>(.*?)</item>", xml, flags=re.DOTALL | re.IGNORECASE)

    if org_name:
        org_name = normalize_company_name(org_name)
        org = db.query(Organization).filter(Organization.name == org_name).one_or_none()
        if not org:
            org = Organization(name=org_name, verified=False)
            db.add(org)
            db.commit()
            db.refresh(org)
    else:
        org = None

    added = 0
    for item in items:
        link_match = re.search(r"<link>(.*?)</link>", item, flags=re.IGNORECASE)
        title_match = re.search(r"<title>(.*?)</title>", item, flags=re.IGNORECASE)
        jurl = link_match.group(1).strip() if link_match else None
        title = title_match.group(1).strip() if title_match else "Job"

        if not jurl:
            continue

        existing = db.query(JobPost).filter(JobPost.url == jurl).one_or_none()
        publication = re.search(r"<pubDate>(.*?)</pubDate>", item, re.IGNORECASE)
        if publication:
            try:
                day = parsedate_to_datetime(publication[1].strip()).date().isoformat()
            except (ValueError, TypeError, OverflowError):
                day = None
        else:
            day = None
        if existing:
            if day:
                _save_publication(db, existing, day)
            existing.last_seen = datetime.utcnow()
            db.add(existing)
            continue

        jp = JobPost(
            source="rss",
            url=jurl,
            source_url=jurl,
            application_url=jurl,
            title_raw=title,
            org_id=org.id if org else None,
            description_raw="",
        )
        db.add(jp)
        if day:
            db.flush()
            _save_publication(db, jp, day)
        added += 1

    db.commit()
    return added


def _save_publication(db, job, day):
    entry = db.query(JobEntities).filter_by(job_id=job.id).one_or_none()
    if entry is None:
        entry = JobEntities(job_id=job.id)
        db.add(entry)
    entry.entities = {**(entry.entities or {}), "published_at": day}
