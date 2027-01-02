"""Recheck selected publisher listings without rewriting the original advert."""

from datetime import datetime, timezone
from time import sleep

import httpx
from sqlalchemy import select, update

from ..db.models import JobPost
from .vacancy import myjobmag_expiry_evidence

MAX_BYTES = 2 * 1024 * 1024
LISTING_PREFIXES = tuple(
    f"https://www.myjobmag.co.ke/{path}/" for path in ("job", "jobs", "readjob")
)


BM_ORIGIN = "https://www.brightermonday.co.ke"
BM_LISTINGS = BM_ORIGIN + "/listings/"


def _check_directory(client: httpx.Client, url: str) -> str:
    """Follow only permanent, same-origin listing redirects to the exact directory."""
    for _ in range(4):
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code == 200:
                return (
                    "directory"
                    if url.rstrip("/") == BM_ORIGIN + "/jobs"
                    else "unconfirmed"
                )
            if response.status_code not in (301, 308):
                return f"http_{response.status_code}"
            location = response.headers.get("location")
            if not location:
                return "unconfirmed"
            url = str(response.url.join(location))
            if (
                not url.startswith(BM_LISTINGS)
                and url.rstrip("/") != BM_ORIGIN + "/jobs"
            ):
                return "unconfirmed"
    return "unconfirmed"


def _check_page(client: httpx.Client, url: str) -> tuple[str, str | None]:
    try:
        if url.startswith(BM_LISTINGS):
            return _check_directory(client, url), None
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code != 200:
                return f"http_{response.status_code}", None
            page = bytearray()
            for chunk in response.iter_bytes(chunk_size=65536):
                if len(page) + len(chunk) > MAX_BYTES:
                    return "oversize", None
                page.extend(chunk)
    except (httpx.HTTPError, httpx.InvalidURL):
        return "fetch_failed", None
    evidence = myjobmag_expiry_evidence(page.decode("utf-8", errors="replace"))
    return ("expired" if evidence else "unconfirmed"), evidence


def _observe(urls: dict[int, str], statuses: dict[int, str]):
    confirmed = {}
    attempted = False
    with httpx.Client(timeout=15, trust_env=False) as client:
        for job_id, url in urls.items():
            if not url.startswith((*LISTING_PREFIXES, BM_LISTINGS)):
                statuses[job_id] = "unsupported"
                continue
            if attempted:
                sleep(1)
            attempted = True
            status, evidence = _check_page(client, url)
            statuses[job_id] = status
            if status == "http_429":
                break
            if evidence or status == "directory":
                confirmed[job_id] = (
                    url,
                    evidence,
                    datetime.now(timezone.utc).replace(tzinfo=None),
                )
    return confirmed


def recheck_expiry(session_factory, job_ids: list[int], *, apply: bool = False):
    """Release the read transaction before doing network I/O."""
    if not 1 <= len(job_ids) <= 60 or min(job_ids) < 1:
        raise ValueError("Supply 1 to 60 positive job IDs.")
    eligible = JobPost.available_to_seekers() & JobPost.expiry_evidence.is_(None)
    # A separate application destination takes precedence over a listing redirect.
    checkable = (
        ~JobPost.url.startswith(BM_LISTINGS) | ~JobPost.has_distinct_destination()
    )
    with session_factory() as db:
        urls = dict(
            db.execute(
                select(JobPost.id, JobPost.url)
                .where(JobPost.id.in_(job_ids), eligible, checkable)
                .order_by(JobPost.id)
            ).all()
        )
    statuses = {i: "not_checked" if i in urls else "ineligible" for i in job_ids}
    confirmed = _observe(urls, statuses)
    updated = []
    if apply and confirmed:
        with session_factory() as db, db.begin():
            for job_id, (url, evidence, observed) in confirmed.items():
                stmt = update(JobPost).where(
                    JobPost.id == job_id, JobPost.url == url, eligible
                )
                if evidence:
                    stmt = stmt.values(
                        expiry_evidence=evidence, expiry_observed_at=observed
                    )
                else:
                    # Do not suppress a distinct source or application link.
                    stmt = stmt.where(
                        JobPost.directory_observed_at.is_(None),
                        ~JobPost.has_distinct_destination(),
                    ).values(directory_observed_at=observed)
                result = db.execute(stmt)
                if result.rowcount:
                    updated.append(job_id)
                else:
                    statuses[job_id] = "changed_since_read"
    return {"dry_run": not apply, "statuses": statuses, "updated": updated}
