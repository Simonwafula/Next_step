# Generic HTML ingest for government career/vacancy pages.
from __future__ import annotations

import io
import logging
import re
import time
import zipfile
from datetime import datetime
from typing import Iterable, List, Optional, Tuple
from urllib.parse import unquote, urljoin, urlparse
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...db.models import JobPost, Location, Organization
from ...normalization.companies import normalize_company_name
from ...normalization.locations import normalize_location
from ...scrapers.vacancy import block_text
from ...services.deduplication_service import DeduplicationService
from ..gov_quality import (
    DOCUMENT_EXTENSIONS,
    canonicalize_url,
    document_extension,
    has_non_job_head_signal,
    host_is_allowed,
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
from ..telemetry import record_http_error, record_response

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - optional dependency
    PdfReader = None

logger = logging.getLogger(__name__)

DEFAULT_KEYWORDS = [
    "job",
    "jobs",
    "vacan",
    "career",
    "recruit",
    "advert",
    "opening",
    "opportun",
    "position",
    "appointment",
    "intern",
    "attachment",
    "graduate",
    "fellowship",
]
NEGATIVE_KEYWORDS = [
    "no vacancy",
    "no vacancies",
    "no open positions",
    "no openings",
    "no jobs",
    "no current openings",
]
GENERIC_LINK_TEXT = {
    "download",
    "view",
    "view advert",
    "view ad",
    "open",
    "details",
    "click here",
    "here",
    "apply",
}

MAX_DESCRIPTION_CHARS = 4000
# Long HTML adverts can place mandatory qualifications after 10,000 characters.
MAX_HTML_DESCRIPTION_CHARS = 20000
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024

_DOCX_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_APPLY_TEXT_PATTERN = re.compile(
    r"^(?:"
    r"apply(?:\s+(?:now|online|here|today|for\s+(?:this\s+)?(?:job|position|post|vacancy|role)))?"
    r"|click\s+(?:here\s+)?to\s+apply"
    r"|submit\s+(?:your\s+|an\s+)?application"
    r"|start\s+(?:your\s+)?application"
    r"|e-?recruit(?:ment)?"
    r"|online\s+application"
    r")$",
    re.IGNORECASE,
)
_APPLY_HREF_PATTERN = re.compile(
    r"(?:^|[/_.?=&-])(?:apply|application|applications|erecruit|e-recruit|erecruitment|e-recruitment)(?:[/_.?=&-]|$)",
    re.IGNORECASE,
)


def _coerce_list(value) -> List[str]:
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()]


def _has_keyword(text: str, keywords: Iterable[str]) -> bool:
    haystack = (text or "").lower()
    return any(keyword.lower() in haystack for keyword in keywords if keyword)


def _title_from_url(url: str) -> str:
    parsed = urlparse(url)
    filename = parsed.path.rstrip("/").split("/")[-1]
    if not filename:
        return "Job posting"
    filename = unquote(filename)
    for ext in DOCUMENT_EXTENSIONS:
        if filename.lower().endswith(ext):
            filename = filename[: -len(ext)]
            break
    title = filename.replace("-", " ").replace("_", " ").strip()
    return title[:255] if title else "Job posting"


def _clean_text(text: str) -> str:
    return " ".join((text or "").split()).strip()


def _best_anchor_text(anchor) -> str:
    text = (anchor.get_text() or anchor.get("title") or "").strip()
    if text:
        lowered = text.lower()
    else:
        lowered = ""
    if not text or lowered in GENERIC_LINK_TEXT or len(text) < 4:
        parent = anchor.find_parent(["tr", "li", "article", "section", "div"])
        if parent:
            text = parent.get_text(" ", strip=True)
    return _clean_text(text)[:200]


def _extract_page_content(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "form"]):
        tag.decompose()

    title = ""
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(strip=True)
    elif soup.title and soup.title.get_text(strip=True):
        title = soup.title.get_text(strip=True)

    container = soup.find("article") or soup.find("main") or soup.find("section")
    text = ""
    if container:
        text = block_text(container)
    else:
        body = soup.body
        if body:
            text = block_text(body)

    title = _clean_text(title)
    if text and len(text) > MAX_HTML_DESCRIPTION_CHARS:
        text = text[:MAX_HTML_DESCRIPTION_CHARS]

    return title, text


def _extract_pdf_text(content: bytes) -> str:
    if PdfReader is None:
        return ""
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in list(reader.pages)[:60]:
            pages.append(page.extract_text() or "")
        return "\n".join(
            _clean_text(line)
            for page in pages
            for line in page.splitlines()
            if line.strip()
        )[:MAX_DESCRIPTION_CHARS]
    except Exception:
        return ""


def _extract_docx_text(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            with archive.open("word/document.xml") as document:
                root = ElementTree.fromstring(document.read())
        chunks = []
        for paragraph in root.iter(f"{_DOCX_NS}p"):
            text = "".join(node.text or "" for node in paragraph.iter(f"{_DOCX_NS}t"))
            if text.strip():
                chunks.append(text)
        return "\n".join(_clean_text(chunk) for chunk in chunks)[:MAX_DESCRIPTION_CHARS]
    except Exception:
        return ""


def _extract_document_text_from_bytes(url: str, content: bytes) -> str:
    if not content or len(content) > MAX_DOCUMENT_BYTES:
        return ""
    extension = document_extension(url)
    if extension == ".pdf":
        return _extract_pdf_text(content)
    if extension == ".docx":
        return _extract_docx_text(content)
    return ""


def _extract_document_text(url: str, client: httpx.Client) -> str:
    """Backwards-compatible helper used by older callers/tests."""
    if not is_safe_public_url(url, resolve=True):
        return ""
    try:
        resp = client.get(url)
        if resp.status_code >= 400 or len(resp.content) > MAX_DOCUMENT_BYTES:
            return ""
        return _extract_document_text_from_bytes(url, resp.content)
    except Exception:
        return ""


def _extract_salary_from_text(
    text: str,
) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """
    Extract salary information from text content.
    Returns (salary_min, salary_max, currency)

    Minimum salary threshold: 5,000 KES (very basic minimum)
    Maximum salary threshold: 50,000,000 KES (reasonable upper limit)
    """
    if not text:
        return None, None, None

    # Minimum realistic salary thresholds
    MIN_SALARY_KES = 5000  # Minimum realistic monthly salary
    MAX_SALARY_KES = 50000000  # Maximum reasonable salary
    MIN_SALARY_USD = 50  # Minimum USD salary
    MAX_SALARY_USD = 500000  # Maximum reasonable USD salary

    # Salary patterns for Kenyan job postings - ordered by specificity
    patterns = [
        # Kenyan format with /= suffix: Kshs. 157,427 – Kshs. 234,431/=
        (
            r"(?:KSH|KSh|Kshs?|KES)\.?\s*([\d,]+)(?:/=)?\s*[-–to]+\s*(?:KSH|KSh|Kshs?|KES)?\.?\s*([\d,]+)(?:/=)?",
            "KES",
            False,
        ),
        # K notation range: KES 80k-120k (requires 'k' after number)
        (
            r"(?:KSH|KSh|Kshs?|KES)\.?\s*(\d+)\s*k\s*[-–to]+\s*(?:KSH|KSh|Kshs?|KES)?\.?\s*(\d+)\s*k",
            "KES",
            True,
        ),
        # Standard KSH range: KSH 50,000 - 100,000 (require comma for larger numbers)
        (r"(?:KSH|KSh|Kshs?|KES)\.?\s*([\d,]+)\s*[-–to]+\s*([\d,]+)", "KES", False),
        # Salary range pattern: "salary of between X and Y"
        (
            r"salary\s+(?:of\s+)?(?:between\s+)?(?:KSH|KSh|Kshs?|KES)?\.?\s*([\d,]+)\s*(?:and|to|-|–)\s*(?:KSH|KSh|Kshs?|KES)?\.?\s*([\d,]+)",
            "KES",
            False,
        ),
        # Single Kenyan value with /= suffix (more specific - must have /=)
        (r"(?:KSH|KSh|Kshs?|KES)\.?\s*([\d,]+)/=", "KES", False),
        # K notation single with explicit 'k': KES 80k
        (r"(?:KSH|KSh|Kshs?|KES)\.?\s*(\d+)\s*k\b", "KES", True),
        # USD range
        (r"\$\s*([\d,]+)\s*[-–to]+\s*\$?\s*([\d,]+)", "USD", False),
        # "Salary: X to Y" format (requires explicit "salary" keyword)
        (r"salary[:\s]+([\d,]+)\s*[-–to]+\s*([\d,]+)", "KES", False),
        # "Salary: X" format with comma (requires comma for validity)
        (r"salary[:\s]+([\d,]+)", "KES", False),
    ]

    def clean_value(val: str) -> float:
        cleaned = val.replace(" ", "").replace(",", "").replace("/=", "")
        return float(cleaned)

    def is_valid_salary(val: float, currency: str) -> bool:
        """Check if salary value is within reasonable bounds."""
        if currency == "USD":
            return MIN_SALARY_USD <= val <= MAX_SALARY_USD
        else:  # KES
            return MIN_SALARY_KES <= val <= MAX_SALARY_KES

    for pattern, currency, is_k_notation in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            try:
                if len(groups) >= 2 and groups[1]:
                    # Range
                    val1 = clean_value(groups[0])
                    val2 = clean_value(groups[1])
                    if is_k_notation:
                        val1 *= 1000
                        val2 *= 1000
                    if is_valid_salary(val1, currency) and is_valid_salary(
                        val2, currency
                    ):
                        return min(val1, val2), max(val1, val2), currency
                elif len(groups) >= 1 and groups[0]:
                    # Single value
                    val = clean_value(groups[0])
                    if is_k_notation:
                        val *= 1000
                    if is_valid_salary(val, currency):
                        return val, val, currency
            except (ValueError, AttributeError):
                continue

    return None, None, None


def _extract_seniority_from_text(title: str, description: str) -> Optional[str]:
    """Extract seniority level from title and description."""
    combined_text = f"{title} {description}".lower()

    seniority_mapping = {
        "entry": [
            "entry level",
            "entry-level",
            "junior",
            "graduate",
            "trainee",
            "intern",
            "attachment",
        ],
        "mid": ["mid level", "mid-level", "intermediate", "experienced"],
        "senior": ["senior", "lead", "principal", "sr.", "sr "],
        "management": ["manager", "supervisor", "team lead", "head of", "head,"],
        "executive": ["director", "executive", "c-level", "ceo", "cfo", "cto", "chief"],
    }

    for seniority, keywords in seniority_mapping.items():
        for keyword in keywords:
            if keyword in combined_text:
                return seniority

    # Default to mid if no specific level found
    return "mid"


def _looks_like_non_job_document(title: str, description: str) -> bool:
    """Best-effort filter to keep gov_careers focused on roles, not tenders/notices."""
    return has_non_job_head_signal(title, "", description)


def _looks_like_job_page(
    url: str, title: str, description: str, *, is_doc: bool
) -> bool:
    """Heuristic: keep pages that look like actual job postings.

    Government sites contain many pages with 'opportunities' that are not jobs.
    This filter aims to remove obvious non-job pages while retaining job adverts.
    """
    return looks_like_job_advert(url, title, description, is_doc=is_doc)


def _new_stats() -> dict:
    return {
        "attempted": 0,
        "succeeded": 0,
        "failed": 0,
        "http_errors": 0,
        "network_errors": 0,
        "blocked": 0,
        "links_considered": 0,
        "links_skipped": 0,
        "links_matched": 0,
        "detail_fetches": 0,
        "documents": 0,
        "filtered": {},
        "statuses": [],
        "errors": [],
    }


def _init_stats(stats: dict) -> dict:
    defaults = _new_stats()
    for key, value in defaults.items():
        stats.setdefault(key, value)
    if not isinstance(stats.get("filtered"), dict):
        stats["filtered"] = {}
    return stats


def _record_fetch_error(stats: dict, message: str) -> None:
    errors = stats.setdefault("errors", [])
    if len(errors) < 20:
        errors.append(message[:300])


def _record_status(stats: dict, status_code: int) -> None:
    statuses = stats.setdefault("statuses", [])
    if len(statuses) < 30:
        statuses.append(int(status_code))


def _is_retryable_status(status_code: int) -> bool:
    return status_code in {408, 425, 429} or status_code >= 500


def _safe_fetch(
    client: httpx.Client,
    url: str,
    *,
    retries: int,
    retry_backoff_s: float,
    stats: dict,
    kind: str,
) -> Optional[httpx.Response]:
    stats["attempted"] = int(stats.get("attempted") or 0) + 1
    if not is_safe_public_url(url, resolve=True):
        stats["failed"] = int(stats.get("failed") or 0) + 1
        stats["blocked"] = int(stats.get("blocked") or 0) + 1
        _record_fetch_error(stats, f"{kind}: blocked unsafe URL: {url}")
        logger.warning("Blocked unsafe government-source URL: %s", url)
        return None

    for attempt in range(max(0, retries) + 1):
        try:
            resp = client.get(url)
        except Exception as exc:  # pragma: no cover - network dependent
            if attempt < max(0, retries):
                time.sleep(max(0.0, retry_backoff_s) * (2**attempt))
                continue
            stats["failed"] = int(stats.get("failed") or 0) + 1
            record_http_error(url, str(exc))
            stats["network_errors"] = int(stats.get("network_errors") or 0) + 1
            _record_fetch_error(stats, f"{kind}: {type(exc).__name__}: {url}: {exc}")
            logger.warning("Gov source fetch error: %s (%s)", url, exc)
            return None

        status = int(resp.status_code)
        if status >= 400:
            if _is_retryable_status(status) and attempt < max(0, retries):
                time.sleep(max(0.0, retry_backoff_s) * (2**attempt))
                continue
            stats["failed"] = int(stats.get("failed") or 0) + 1
            record_response(resp, page=kind == "list", url=url, check=False)
            stats["http_errors"] = int(stats.get("http_errors") or 0) + 1
            _record_status(stats, status)
            _record_fetch_error(stats, f"{kind}: HTTP {status}: {url}")
            logger.warning("Gov source fetch failed: %s (%s)", url, status)
            return resp

        record_response(resp, page=kind == "list", url=url, check=False)
        stats["succeeded"] = int(stats.get("succeeded") or 0) + 1
        _record_status(stats, status)
        return resp

    return None  # pragma: no cover - defensive


def _choose_title(anchor_text: str, page_title: str, url: str) -> str:
    anchor = _clean_text(anchor_text)
    page = _clean_text(page_title)
    if page and not is_generic_title(page):
        return page[:255]
    if anchor and not is_generic_title(anchor):
        return anchor[:255]
    derived = _title_from_url(url)
    if derived and not is_generic_title(derived):
        return derived[:255]
    return (page or anchor or derived or "Job posting")[:255]


def _find_application_url(
    html: str,
    *,
    base_url: str,
    seed_url: str,
    allowed_hosts: Iterable[str],
    seed_keys: set[str],
    restrict_hosts: bool,
) -> Optional[str]:
    soup = BeautifulSoup(html, "html.parser")
    fallback = None
    current_key = url_dedupe_key(base_url)
    for anchor in soup.find_all("a", href=True):
        href = (anchor.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full = urljoin(base_url, href)
        canonical = canonicalize_url(full)
        if not canonical or url_dedupe_key(canonical) == current_key:
            continue
        if not is_safe_public_url(canonical, resolve=False):
            continue
        if is_social_or_share_url(canonical) or is_auth_url(canonical):
            continue
        if is_listing_or_archive_url(canonical, seed_keys=seed_keys):
            continue
        if restrict_hosts and not host_is_allowed(
            canonical, seed_url=seed_url, allowed_hosts=allowed_hosts
        ):
            continue
        text = _clean_text(anchor.get_text(" ", strip=True))
        target = f"{urlparse(canonical).path}?{urlparse(canonical).query}".lower()
        if _APPLY_TEXT_PATTERN.match(text):
            return canonical
        if fallback is None and _APPLY_HREF_PATTERN.search(target):
            fallback = canonical
    return fallback


def _validate_request_target(request: httpx.Request) -> None:
    """Check every outbound target, including redirects handled by HTTPX."""
    if not is_safe_public_url(str(request.url), resolve=True):
        raise ValueError("Blocked non-public government source URL")


def ingest_gov_careers(db: Session, **src) -> int:
    list_urls = _coerce_list(src.get("list_urls") or src.get("url"))
    if not list_urls:
        return 0

    # Allow non-government sources to reuse this connector while preserving the
    # JobPost.source attribution (default remains "gov_careers").
    job_source = str(src.get("source") or "gov_careers")[:120]
    restrict_hosts = bool(src.get("restrict_hosts", job_source == "gov_careers"))
    allowed_hosts = _coerce_list(src.get("allowed_hosts"))
    stats = _init_stats(
        src.get("_stats") if isinstance(src.get("_stats"), dict) else {}
    )

    org_name = normalize_company_name(src.get("org") or src.get("name"))
    keywords = _coerce_list(src.get("keywords")) or DEFAULT_KEYWORDS
    max_links = int(src.get("max_links", 200))
    max_detail_pages = int(src.get("max_detail_pages", 20))
    fetch_detail = bool(src.get("fetch_detail", True))
    sector = src.get("sector")
    group = src.get("group")
    county = src.get("county")
    if not sector and group in ("county", "county_assembly"):
        sector = "Government"

    org = None
    if org_name:
        org = db.query(Organization).filter(Organization.name == org_name).one_or_none()
        if not org:
            org = Organization(name=org_name, verified=False, sector=sector)
            db.add(org)
            db.commit()
            db.refresh(org)
        elif sector and not org.sector:
            org.sector = sector
            db.add(org)

    location = None
    if county:
        city, region, country = normalize_location(county)
        location = (
            db.query(Location)
            .filter(
                Location.country == country,
                Location.region == region,
                Location.city == city,
            )
            .one_or_none()
        )
        if not location:
            location = Location(country=country, region=region, city=city, raw=county)
            db.add(location)
            db.flush()

    deduper = DeduplicationService()
    seed_keys = {url_dedupe_key(url) for url in list_urls if canonicalize_url(url)}
    seen_keys: set[str] = set()
    added = 0

    timeout_s = float(src.get("timeout_s") or src.get("timeout") or 30)
    retries = int(src.get("retries") or 1)
    retry_backoff_s = float(src.get("retry_backoff_s") or 1.0)
    user_agent = str(src.get("user_agent") or "NextStepGovMonitor/1.0")

    client = httpx.Client(
        timeout=timeout_s,
        follow_redirects=True,
        event_hooks={"request": [_validate_request_target]},
        headers={"User-Agent": user_agent},
    )

    def _get(url: str, *, kind: str) -> Optional[httpx.Response]:
        return _safe_fetch(
            client,
            url,
            retries=retries,
            retry_backoff_s=retry_backoff_s,
            stats=stats,
            kind=kind,
        )

    try:
        detail_fetches = 0
        for list_url in list_urls:
            canonical_list = canonicalize_url(list_url)
            if not canonical_list:
                stats["links_skipped"] = int(stats.get("links_skipped") or 0) + 1
                continue

            link_candidates: List[tuple[str, str]] = []
            page_title = ""
            page_text = ""
            final_list_url = canonical_list
            is_list_doc = is_document_url(canonical_list)

            if is_list_doc:
                link_candidates.append((canonical_list, ""))
                context_text = canonical_list
                context_has_keyword = _has_keyword(context_text, keywords)
            else:
                resp = _get(canonical_list, kind="list")
                if resp is None or resp.status_code >= 400:
                    continue
                final_list_url = canonicalize_url(str(resp.url)) or canonical_list
                page_title, page_text = _extract_page_content(resp.text)
                context_text = (
                    f"{final_list_url} {page_title} {page_text[:600]}".strip()
                )
                context_has_keyword = _has_keyword(context_text, keywords)
                cheap_seed_keys = seed_keys | {url_dedupe_key(final_list_url)}
                soup = BeautifulSoup(resp.text, "html.parser")
                for anchor in soup.find_all("a", href=True):
                    stats["links_considered"] = (
                        int(stats.get("links_considered") or 0) + 1
                    )
                    href = (anchor.get("href") or "").strip()
                    if not href or href.startswith(
                        ("#", "javascript:", "mailto:", "tel:")
                    ):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    full_url = urljoin(final_list_url, href)
                    canonical = canonicalize_url(full_url)
                    if not canonical:
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    key = url_dedupe_key(canonical)
                    if key in seed_keys or key in seen_keys:
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    if not is_safe_public_url(canonical, resolve=False):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    if is_social_or_share_url(canonical) or is_auth_url(canonical):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    if is_listing_or_archive_url(canonical, seed_keys=cheap_seed_keys):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    if restrict_hosts and not host_is_allowed(
                        canonical,
                        seed_url=final_list_url,
                        allowed_hosts=allowed_hosts,
                    ):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    text = _best_anchor_text(anchor)
                    is_doc = is_document_url(canonical)
                    link_lower = f"{canonical} {text}".lower()
                    if not (
                        _has_keyword(link_lower, keywords)
                        or (is_doc and context_has_keyword)
                    ):
                        stats["links_skipped"] = (
                            int(stats.get("links_skipped") or 0) + 1
                        )
                        continue
                    link_candidates.append((canonical, text))

            matched_links = 0
            for canonical, anchor_text in link_candidates[:max_links]:
                key = url_dedupe_key(canonical)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                matched_links += 1
                stats["links_matched"] = int(stats.get("links_matched") or 0) + 1

                is_doc = is_document_url(canonical)
                hashes = deduper.url_hashes(canonical)
                existing = (
                    db.query(JobPost)
                    .filter(or_(JobPost.url == canonical, JobPost.url_hash.in_(hashes)))
                    .first()  # Use first() instead of one_or_none() to handle duplicates
                )
                if existing:
                    existing.last_seen = datetime.utcnow()
                    db.add(existing)
                    continue

                description = ""
                application_url: Optional[str] = None
                title = _choose_title(anchor_text, "", canonical)

                if fetch_detail and detail_fetches < max_detail_pages:
                    detail_fetches += 1
                    stats["detail_fetches"] = int(stats.get("detail_fetches") or 0) + 1
                    if is_doc:
                        stats["documents"] = int(stats.get("documents") or 0) + 1
                        detail_resp = _get(canonical, kind="document")
                        if detail_resp is not None and detail_resp.status_code < 400:
                            content = detail_resp.content or b""
                            if len(content) <= MAX_DOCUMENT_BYTES:
                                description = _extract_document_text_from_bytes(
                                    canonical, content
                                )
                            title = _choose_title(anchor_text, "", canonical)
                    else:
                        detail_resp = _get(canonical, kind="detail")
                        if detail_resp is not None and detail_resp.status_code < 400:
                            detail_title, page_text = _extract_page_content(
                                detail_resp.text
                            )
                            title = _choose_title(anchor_text, detail_title, canonical)
                            description = page_text
                            application_url = _find_application_url(
                                detail_resp.text,
                                base_url=canonicalize_url(str(detail_resp.url))
                                or canonical,
                                seed_url=final_list_url,
                                allowed_hosts=allowed_hosts,
                                seed_keys=seed_keys,
                                restrict_hosts=restrict_hosts,
                            )
                elif not fetch_detail:
                    description = anchor_text

                if not _looks_like_job_page(
                    canonical, title, description, is_doc=is_doc
                ):
                    combined = f"{canonical} {title} {description}"
                    if is_spam_content(combined):
                        reason = "spam"
                    elif has_non_job_head_signal(title, canonical, description):
                        reason = "non_job_signal"
                    elif is_generic_title(title):
                        reason = "generic_title"
                    else:
                        reason = "insufficient_job_signals"
                    filtered = stats.setdefault("filtered", {})
                    filtered[reason] = int(filtered.get(reason) or 0) + 1
                    continue

                # Extract salary and seniority from description
                salary_min, salary_max, currency = _extract_salary_from_text(
                    description
                )
                seniority = _extract_seniority_from_text(title, description)

                jp = JobPost(
                    source=job_source,
                    url=canonical,
                    source_url=canonical,
                    application_url=application_url or canonical,
                    url_hash=hashes[0],
                    title_raw=title[:255],
                    org_id=org.id if org else None,
                    location_id=location.id if location else None,
                    description_raw=description or None,
                    attachment_flag=is_doc,
                    salary_min=salary_min,
                    salary_max=salary_max,
                    currency=currency,
                    seniority=seniority,
                )
                db.add(jp)
                added += 1

            # No listing-page fallback: seed/listing pages must never be stored
            # as job posts. Real openings are discovered from links above.

        stats["added"] = added
        db.commit()
    finally:
        client.close()

    return added
