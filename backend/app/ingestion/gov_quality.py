"""Shared URL/content quality checks for government job sources.

The government ingestion connector and the quarantine service both use these
helpers so that link filtering is consistent between new ingests and cleanup
of existing rows.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from functools import lru_cache
from typing import Iterable
from urllib.parse import parse_qsl, unquote, urlencode, urlparse, urlunparse

DOCUMENT_EXTENSIONS = (".pdf", ".doc", ".docx")

_OFFICIAL_HOST_SUFFIXES = (
    ".go.ke",
    ".or.ke",
    ".ac.ke",
    ".mil.ke",
    ".sc.ke",
)

_SOCIAL_HOSTS = (
    "facebook.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "pinterest.com",
    "whatsapp.com",
    "wa.me",
    "t.me",
    "telegram.me",
    "telegram.org",
    "instagram.com",
    "reddit.com",
    "tumblr.com",
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "addtoany.com",
    "sharethis.com",
    "buffer.com",
    "getpocket.com",
)

_SHARE_URL_HINTS = (
    "sharer.php",
    "intent/tweet",
    "intent/post",
    "addtoany",
    "sharethis",
    "share=",
    "/share/",
    "share?",
)

_TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "msclkid",
    "_ga",
    "mc_cid",
    "mc_eid",
}

_CACHE_QUERY_KEYS = {
    "tk",
    "ver",
    "refresh",
    "wpdmdl",
}

_SECOND_LEVEL_SUFFIXES = {
    "go.ke",
    "or.ke",
    "ac.ke",
    "co.ke",
    "ne.ke",
    "sc.ke",
    "me.ke",
    "info.ke",
    "mobi.ke",
}

_SPAM_PATTERNS = (
    r"\bsitus\s+slot\b",
    r"\bslot\s+gacor\b",
    r"\blink\s+alternatif\b",
    r"\bgacor\b",
    r"\bmaxwin\b",
    r"\btogel\b",
    r"\bjudi\s+online\b",
    r"\bcasino\s+online\b",
    r"\bparental\s+control\s+app\b",
    r"\bpastory\b",
    r"\bsitus\s+resmi\b",
    r"\bdaftar\s+akun\b",
)

# Unambiguous phrases that identify a non-job document/page in a title or URL.
_NON_JOB_STRONG_PATTERNS = (
    r"\bhansard\b",
    r"\border\s+paper\b",
    r"\bannual\s+development\s+plan\b",
    r"\bcounty\s+integrated\s+development\s+plan\b",
    r"\bfiscal\s+strategy\b",
    r"\bbudget\s+(?:report|statement|speech|estimates?)\b",
    r"\baudited\s+accounts?\b",
    r"\bfinancial\s+statements?\b",
    r"\bpublic\s+participation\b",
    r"\brequest\s+for\s+(?:proposals?|quotations?|bids?)\b",
    r"\bcall\s+for\s+(?:proposals?|consultanc(?:y|ies))\b",
    r"\bterms?\s+of\s+reference\b",
    r"\bexpression\s+of\s+interest\b",
    r"\bpre-?qualification\b",
    r"\bpre-?bid\b",
    r"\bpre-?tender\b",
    r"\binvitation\s+(?:to|for)\s+(?:tender|bids?|quotations?|proposals?)\b",
    r"\btender\s+(?:notice|document|documents|no\.?|number|for|addendum|ref(?:erence)?)\b",
    r"\bprocurement\s+(?:notice|plan|documents?|opportunit(?:y|ies)|addendum)\b",
    r"\bnotice\s+of\s+tender\b",
    r"\bbid\s+(?:document|submission|bond|security)\b",
    r"\baddendum\b",
    r"\bam+ended\s+price\b",
    r"\bprice\s+schedule\b",
    r"\bbill\s+of\s+quantities\b",
    r"\besia\s+report\b",
    r"\benvironmental\s+and\s+social\s+impact\b",
    r"\bfeasibility\s+study\b",
    r"\bstrategic\s+plan\b",
    r"\bannual\s+report\b",
    r"\binvestment\s+profile\b",
    r"\bdata\s+privacy\s+statement\b",
    r"\bprivacy\s+(?:policy|statement)\b",
    r"\bquality\s+policy\b",
    r"\baccess\s+to\s+information\s+(?:policy|act)\b",
    r"\bati\s+policy\b",
    r"\bcomplaints?\s+(?:log\s+)?register\b",
    r"\bsalary\s+structure\b",
    r"\bpublic\s+notice\b",
    r"\bnotice\s+of\s+cancellation\b",
    r"\badvert(?:isement)?\s+cancellation\b",
    r"\bcancellation\s+of\s+(?:advert|advertisement|tender|procurement)\b",
    r"\bshortlisted\s+candidates?\s+for\b",
    r"\blist\s+of\s+(?:all\s+)?(?:applicants|shortlisted)\b",
    r"\binterview\s+(?:schedule|results?)\b",
    r"\bselection\s+panel\s+(?:advert|notice|application|results)\b",
    r"\bclosure\s+of\s+recruitment\b",
    r"\bclosed\s+recruitment\b",
    r"\brecruitment\s+exercise\s+closed\b",
    r"\bemployment\s+opportunit(?:y|ies)\b[^\n]{0,60}\bclosed\b",
    r"\bjob\s+application\s+form\b",
    r"\bemployment\s+application\s+form\b",
    r"\bapplication\s+form\s+for\s+(?:employment|job)\b",
    r"\bvetting\b",
    r"\bcommittee\s+(?:on|for)\b",
    r"\bcomposition\s+of\s+(?:the\s+)?commission\b",
    r"\bmembership\s+of\s+the\s+commission\b",
    r"\bservice\s+charter\b",
    r"\bmkataba\s+wa\s+huduma\b",
    r"\binformation\s+sheet\b",
    r"\binterview\s+instructions?\b",
    r"\bonline\s+video\s+interviews?\b",
    r"\bact,?\s+(?:19|20)\d{2}\b",
    r"\bact\s+no\.?\s*\d+\s+of\s+\d{4}\b",
    r"\btraining\s*(?:&|and)\s*capacity\s+development\b",
    r"\bshortlisted\b",
    r"\bcancell?ed\b",
    r"\bapplication\s+form\b",
    r"\b(?:leave|clearance|next\s+of\s+kin|promotion)\s+form\b",
    r"\bapplication\s+user\s+guide\b",
    r"\bdefaulters?\b",
    r"\bregistration\s+(?:document|of\s+(?:suppliers|contractors|service\s+providers))\b",
    r"\bsupply,?\s+delivery,?\s+installation\b",
    r"\bfees?\s*(?:&|and)\s*charges\b",
    r"\b(?:hr|human\s+resource)\s+manual\b",
    r"\bfinance\s+bill\b",
    r"\bbursar(?:y|ies)\b",
    r"\bscholarships?\b",
    r"\bstanding\s+orders?\b",
    r"\bbill\s+tracker\b",
    r"\bpolitical\s+parties\b",
    r"\bhustler\b",
    r"\bterms\s+(?:and|&)\s+conditions\b",
    r"\btnc\b",
    r"\bapproval\s+hearing\b",
    r"\bnominees?\s+to\s+the\s+position\b",
    r"\binternal\s+audit\s+department\b",
    r"\bclearance\s+certificate\b",
    r"\bprovision\s+for\s+(?:repair|supply|construction|maintenance|services?)\b",
    r"\{\{",
)

# Strong non-job document phrases checked against the first part of a body.
# Deliberately narrower than the title/URL list: ordinary job descriptions
# mention e.g. financial statements, feasibility studies, or strategic plans.
_DESC_NON_JOB_PATTERNS = (
    r"\bhansard\b",
    r"\border\s+paper\b",
    r"\bannual\s+development\s+plan\b",
    r"\bcounty\s+integrated\s+development\s+plan\b",
    r"\bbudget\s+speech\b",
    r"\brequest\s+for\s+(?:proposals?|quotations?|bids?)\b",
    r"\bcall\s+for\s+(?:proposals?|consultanc(?:y|ies))\b",
    r"\bterms?\s+of\s+reference\b",
    r"\bexpression\s+of\s+interest\b",
    r"\bpre-?qualification\b",
    r"\bpre-?bid\b",
    r"\bpre-?tender\b",
    r"\binvitation\s+(?:to|for)\s+(?:tender|bids?|quotations?|proposals?)\b",
    r"\btender\s+(?:notice|document|documents|no\.?|number|for|addendum|ref(?:erence)?)\b",
    r"\bprocurement\s+(?:notice|plan|documents?|addendum)\b",
    r"\bbid\s+(?:document|submission|bond|security)\b",
    r"\baddendum\b",
    r"\bam+ended\s+price\b",
    r"\bprice\s+schedule\b",
    r"\bbill\s+of\s+quantities\b",
    r"\besia\s+report\b",
    r"\binvestment\s+profile\b",
    r"\bdata\s+privacy\s+statement\b",
    r"\bprivacy\s+(?:policy|statement)\b",
    r"\bquality\s+policy\b",
    r"\baccess\s+to\s+information\s+policy\b",
    r"\bati\s+policy\b",
    r"\bcomplaints?\s+(?:log\s+)?register\b",
    r"\bnotice\s+of\s+cancellation\b",
    r"\badvert(?:isement)?\s+cancellation\b",
    r"\bcancellation\s+of\s+(?:advert|advertisement|tender|procurement)\b",
    r"\bshortlisted\s+candidates?\s+for\b",
    r"\blist\s+of\s+(?:all\s+)?(?:applicants|shortlisted)\b",
    r"\binterview\s+(?:schedule|results?)\b",
    r"\bselection\s+panel\s+(?:advert|notice|application|results)\b",
    r"\bclosure\s+of\s+recruitment\b",
    r"\bclosed\s+recruitment\b",
    r"\brecruitment\s+exercise\s+closed\b",
    r"\bemployment\s+opportunit(?:y|ies)\b[^\n]{0,60}\bclosed\b",
    r"\bvetting\s+(?:of|for)\b",
    r"\bthere\s+are\s+no\b[^.]{0,100}\bat\s+the\s+moment\b",
    r"\bno\s+(?:job\s+)?vacanc(?:y|ies)\s+at\s+the\s+moment\b",
    r"\bno\s+current\s+(?:openings?|vacanc(?:y|ies)|jobs?)\b",
)

# Terms that indicate procurement documents but also appear in real job
# titles (e.g. "Senior Procurement Officer"). They only reject a title/URL
# when the title does not read like a role.
_AMBIGUOUS_NON_JOB_TERMS = (
    "tender",
    "procurement",
    "consultancy",
    "consulting services",
    "proposal",
    "quotation",
    "pre-qualification",
    "prequalification",
    "bid",
    "shortlist",
    "shortlisted",
    "closure",
    "closed",
)

_ROLE_TITLE_PATTERN = re.compile(
    r"\b("
    r"officer|manager|director|assistant|coordinator|specialist|analyst|engineer|"
    r"accountant|clerk|secretary|chief|head|deputy|intern|internship|attache|"
    r"lecturer|nurse|driver|guard|technician|technologist|scientist|researcher|"
    r"inspector|supervisor|administrator|executive|consultant|advisor|adviser|"
    r"controller|treasurer|auditor|planner|economist|statistician|architect|"
    r"surveyor|counsel|paralegal|attendant|operator|artisan|craftsman|"
    r"electrician|mechanic|fitter|welder|mason|carpenter|plumber|cook|cleaner|"
    r"messenger|receptionist|typist|stenographer|teacher|tutor|trainer|"
    r"pharmacist|doctor|clinician|midwife|radiographer|psychologist|counsellor|"
    r"counselor|social\s+worker|warden|ranger|constable|sergeant|magistrate|"
    r"judge|registrar|librarian|archivist|curator|editor|designer|producer|"
    r"presenter|journalist|writer|translator|interpreter|pilot|firefighter|"
    r"paramedic|member|commissioner|chairperson|chairman|chair|ceo|cfo|cto|coo|"
    r"fellow|laboratory|lab|ict|finance|human\s+resource|hr|supply\s+chain|"
    r"legal|compliance|risk|credit|investment|underwriting|claims|marketing|"
    r"sales|business\s+development|customer\s+service|quality\s+assurance|"
    r"monitoring|evaluation|programme|program|project|research|policy|planning|"
    r"partnership|resource\s+mobilization|communications|public\s+relations|"
    r"advocacy|outreach|data|geospatial|gis|environment|conservation|forestry|"
    r"agriculture|livestock|veterinary|fisheries|irrigation|water|energy|"
    r"electrical|mechanical|civil|structural|survey|land|valuation|estate|"
    r"facilities|maintenance|transport|logistics|warehouse|store|stores|"
    r"inventory|distribution|dispatch|fleet|aviation|maritime|railway|port|"
    r"marine|meteorolog|climate|radiation|nuclear|petroleum|mining|geothermal|"
    r"renewable|biomedical|medical|clinical|nursing|midwifery|nutrition|"
    r"dietetics|health|education|curriculum|examination|counselling|psychology|"
    r"social\s+work|community|development|prosecutor|judge"
    r")\b",
    re.IGNORECASE,
)

_JOB_TITLE_PATTERN = re.compile(
    r"\b("
    r"vacanc(?:y|ies)|re-?advertisement|advertisement|advert|recruitment|"
    r"careers?|jobs?|position|opening|opportunit(?:y|ies)|interns?|"
    r"internships?|attachment|fellowships?|graduate|employment|appointment"
    r")\b",
    re.IGNORECASE,
)

_JOB_BODY_PATTERNS = (
    r"\bvacanc(?:y|ies)\b",
    r"\badvert(?:isement|ised|isements?)?\b",
    r"\brecruit(?:ment|ing|s)?\b",
    r"applications?\s+(?:are\s+)?(?:invited|welcome|open)",
    r"\binvites?\s+applications\b",
    r"\bsuitably\s+qualified\b",
    r"\bqualified\s+(?:persons?|candidates?|applicants?|individuals?)\b",
    r"\bqualifications?\b",
    r"\brequirements?\b",
    r"\bduties\b",
    r"\bresponsibilit(?:y|ies)\b",
    r"how\s+to\s+apply",
    r"\bclosing\s+date\b",
    r"\bdeadline\b",
    r"\bapplicants?\s+(?:must|should|are\s+required)\b",
    r"\bminimum\s+of\s+\d+\s+years?\b",
    r"\byears?\s+of\s+(?:relevant\s+|working\s+|post[- ]qualification\s+)?experience\b",
    r"\bjob\s+title\b",
    r"\bterms?\s+of\s+service\b",
    r"\bgross\s+salary\b",
    r"\bsalary\s+scale\b",
    r"\bremuneration\b",
    r"\bcontract\s+(?:period|terms|of)\b",
    r"\binternships?\b",
    r"\battachments?\b",
    r"\bfellowships?\b",
    r"\bposition\s+of\b",
    r"\bposts?\b",
    r"\bapplications?\s+should\s+be\b",
    r"\bsend\s+your\s+application\b",
    r"\bapply\s+(?:online|now|through|via)\b",
    r"\bshortlisted\s+candidates?\s+(?:will|shall)\b",
)

_EXPLICIT_VACANCY_PATTERN = re.compile(
    r"\b("
    r"vacanc(?:y|ies)|re-?advertisement|advertisement|advert|recruitment|"
    r"internships?|attachment|fellowships?|applications?\s+(?:are\s+)?invited|"
    r"invites?\s+applications|position\s+of|job\s+advert|job\s+opening"
    r")\b",
    re.IGNORECASE,
)

_GENERIC_TITLE_PATTERNS = (
    r"jobs?",
    r"careers?",
    r"vacanc(?:y|ies)",
    r"job\s+vacanc(?:y|ies)",
    r"job\s+(?:opportunit(?:y|ies)|openings?|posts?|adverts?|advertisements?)",
    r"current\s+(?:opportunit(?:y|ies)|openings?|vacanc(?:y|ies)|jobs?)",
    r"open\s+(?:positions?|vacanc(?:y|ies)|jobs?|opportunit(?:y|ies))",
    r"opportunit(?:y|ies)",
    r"view\s+details",
    r"view\s+advert",
    r"goto\s+post",
    r"job\s+description",
    r"advert(?:isement)?s?",
    r"download",
    r"downloads?",
    r"documents?",
    r"resources?",
    r"forms?",
    r"news(?:\s+updates?)?",
    r"events?",
    r"services?",
    r"maps?",
    r"government",
    r"notices?",
    r"tenders?",
    r"gallery",
    r"vacancy\s+announcement",
    r"employment\s+opportunit(?:y|ies)",
    r"click\s+here\s+to\s+(?:download|view|read)(?:\s+(?:the|this))?(?:\s+\w+){0,4}",
    r"click\s+to\s+(?:download|view|read)(?:\s+(?:the|this))?(?:\s+\w+){0,4}",
    r"download\s+(?:the\s+)?advert(?:\s+here)?",
    r"dowload\s+advert(?:\s+here)?",
)

_GENERIC_TITLE_EXACT = {
    "home",
    "about us",
    "contact us",
    "read more",
    "click here",
    "click here to download advert",
    "click here to download the advert",
    "click to view open vacancies",
    "click to download",
    "download advert here",
    "dowload advert here",
    "advertisement",
    "advert",
    "adverts",
    "vacancies",
    "vacancy",
    "careers",
    "career",
    "jobs",
    "job",
    "opportunities",
    "job opportunities",
    "job vacancies",
    "job openings",
    "view details",
    "goto post",
    "job description",
    "vacancy announcement",
    "+ view all",
    "view all",
    "previous",
    "next",
}


def _is_tracking_key(key: str) -> bool:
    lowered = key.lower()
    return lowered in _TRACKING_QUERY_KEYS or lowered.startswith("utm_")


def _normalize_host(host: str) -> str:
    host = (host or "").strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def canonicalize_url(url: str) -> str:
    """Return a display-safe URL with fragments/tracking params removed."""
    if not url:
        return ""
    raw = url.strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return ""
    scheme = parsed.scheme.lower()
    host = parsed.hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    try:
        port = parsed.port
    except ValueError:
        return ""
    default_port = (scheme == "http" and port == 80) or (
        scheme == "https" and port == 443
    )
    netloc = host if (not port or default_port) else f"{host}:{port}"
    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if path != "/":
        path = path.rstrip("/")
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not _is_tracking_key(k)
    ]
    query = urlencode(sorted(query_items))
    return urlunparse((scheme, netloc, path, "", query, ""))


def url_dedupe_key(url: str) -> str:
    """Canonical key used to group URL variants and fragments."""
    canonical = canonicalize_url(url)
    if not canonical:
        return (url or "").strip().lower()
    parsed = urlparse(canonical)
    host = _normalize_host(parsed.hostname or "")
    path = (parsed.path or "/").rstrip("/").lower() or "/"
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _CACHE_QUERY_KEYS and not _is_tracking_key(k)
    ]
    query = urlencode(sorted(query_items))
    return urlunparse(("https", host, path, "", query, ""))


def _host_matches(host: str, domains: Iterable[str]) -> bool:
    host = _normalize_host(host)
    for domain in domains:
        domain = _normalize_host(str(domain))
        if not domain:
            continue
        if host == domain or host.endswith("." + domain):
            return True
    return False


def registrable_domain(host: str) -> str:
    host = _normalize_host(host)
    if not host:
        return ""
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    suffix = ".".join(labels[-2:])
    if suffix in _SECOND_LEVEL_SUFFIXES:
        return ".".join(labels[-3:])
    return suffix


def is_official_domain(host: str) -> bool:
    host = _normalize_host(host)
    return any(
        host == s.lstrip(".") or host.endswith(s) for s in _OFFICIAL_HOST_SUFFIXES
    )


def host_is_allowed(
    url: str,
    *,
    seed_url: str | None = None,
    allowed_hosts: Iterable[str] = (),
) -> bool:
    parsed = urlparse(url)
    host = _normalize_host(parsed.hostname or "")
    if not host:
        return False
    allowed = {_normalize_host(str(h)) for h in allowed_hosts if str(h).strip()}
    if _host_matches(host, allowed):
        return True
    if is_official_domain(host):
        return True
    if seed_url:
        seed_host = _normalize_host(urlparse(seed_url).hostname or "")
        if seed_host and registrable_domain(host) == registrable_domain(seed_host):
            return True
    return False


def _host_is_local_or_private(host: str) -> bool:
    lowered = _normalize_host(host)
    if not lowered:
        return True
    if lowered in {"localhost", "0.0.0.0", "::1", "[::1]"}:
        return True
    if lowered.endswith((".local", ".internal", ".localhost")):
        return True
    try:
        ip = ipaddress.ip_address(lowered.strip("[]"))
        return not ip.is_global
    except ValueError:
        return False


@lru_cache(maxsize=1024)
def _resolved_host_is_public(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        # DNS may be temporarily unavailable; the fetch itself will fail
        # loudly if the host cannot be resolved.
        return True
    for info in infos:
        address = str(info[4][0]).split("%")[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if not ip.is_global:
            return False
    return True


def is_safe_public_url(url: str, *, resolve: bool = False) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False
    if parsed.username or parsed.password:
        return False
    host = parsed.hostname
    if not host:
        return False
    if _host_is_local_or_private(host):
        return False
    if resolve and not _resolved_host_is_public(_normalize_host(host)):
        return False
    return True


def is_social_or_share_url(url: str) -> bool:
    parsed = urlparse(url)
    host = _normalize_host(parsed.hostname or "")
    if _host_matches(host, _SOCIAL_HOSTS):
        return True
    target = f"{parsed.path}?{parsed.query}".lower()
    return any(hint in target for hint in _SHARE_URL_HINTS)


_AUTH_PATH_PATTERN = re.compile(
    r"/(?:"
    r"login|loginpage|login-page|signin|sign-in|signup|sign-up|"
    r"register|registration|forgot-?password|reset-?password|"
    r"identity-?verification|verify-?identity|oauth2?|sso|saml|auth/callback"
    r")(?:\.(?:aspx|php|html?|jsp|do|action))?(?:/|$)"
)


def is_auth_url(url: str) -> bool:
    parsed = urlparse(url)
    path = (parsed.path or "/").lower()
    if _AUTH_PATH_PATTERN.search(path):
        return True
    query = (parsed.query or "").lower()
    return bool(
        re.search(
            r"(?:^|&)(?:login|signin|signin|signup|register|registration|"
            r"forgotpassword|resetpassword|oauth|sso|returnurl|"
            r"identityverification|verifyidentity)=",
            query,
        )
    )


def is_listing_or_archive_url(url: str, *, seed_keys: Iterable[str] = ()) -> bool:
    canonical = canonicalize_url(url)
    if not canonical:
        return True
    key = url_dedupe_key(canonical)
    seed_set = seed_keys if isinstance(seed_keys, (set, frozenset)) else set(seed_keys)
    if key in seed_set:
        return True
    parsed = urlparse(canonical)
    path = (parsed.path or "/").lower().strip("/")
    if not path:
        return True
    query_lower = (parsed.query or "").lower()
    if re.search(r"(?:^|&)(?:s|q|search|keyword)=", query_lower):
        return True
    if re.search(r"(?:^|&)(?:view=category|catid=|category_id=|tag=)", query_lower):
        return True
    if re.search(
        r"(?:^|&)type=(?:vacancy|vacancies|job|jobs|career|careers|advert|adverts)(?:&|$)",
        query_lower,
    ):
        return True
    if re.search(
        r"(?:^|/)(?:category|tag|tags|author|page|feed|archives?|search|gallery|"
        r"photo-gallery|calendar|events|cart|checkout|my-account|wp-json|"
        r"wp-login\.php|xmlrpc\.php|sitemap[^/]*)(?:/|$)",
        f"/{path}",
    ):
        return True
    if re.search(r"/page/\d+(?:/|$)", f"/{path}"):
        return True
    generic_sections = (
        r"careers?|careers?[_-]?\d+|jobs?|vacanc(?:y|ies)|vacancy-cpsb|"
        r"job-vacanc(?:y|ies)|job-opportunit(?:y|ies)|job-openings?|"
        r"jobs[-_]?listings?[-_]?loop|opportunit(?:y|ies)|open-vacanc(?:y|ies)|"
        r"closed-vacanc(?:y|ies)|career-opportunit(?:y|ies)|advertised-jobs|"
        r"recruitment|jobs-and-internships?|seeking-join-our-team|"
        r"current-openings?|view-all|employment-opportunit(?:y|ies)|"
        r"resources(?:/library)?|document[-_]?library|library|training|"
        r"active(?:jobs?|adverts?)[a-z0-9_-]*|advertstatus[a-z0-9_-]*|"
        r"jobs?[-_]?careers?|careers?[-_]?jobs?|jobs[-_]?(?:and[-_]?)?internships?|"
        r"internships?"
    )
    if re.search(
        rf"(?:^|/)(?:{generic_sections})(?:/home|/index)?"
        r"(?:\.(?:html?|php|aspx?))?$",
        path,
    ):
        return True
    return False


def is_spam_content(text: str) -> bool:
    lowered = (text or "").lower()
    return any(re.search(pattern, lowered) for pattern in _SPAM_PATTERNS)


def is_generic_title(title: str | None) -> bool:
    if not title:
        return True
    cleaned = " ".join(str(title).strip().split())
    if not cleaned:
        return True
    lowered = cleaned.lower().strip(" .:–—-")
    if lowered in _GENERIC_TITLE_EXACT:
        return True
    # Strip common site suffixes, e.g. "Vacancies | The Kenyan Parliament Website".
    base = re.split(r"\s+[|–—-]\s+|\s*[|–—]\s*", cleaned, maxsplit=1)[0].strip()
    base = base.lower().strip(" .:–—-")
    if not base:
        return True
    if base in _GENERIC_TITLE_EXACT:
        return True
    for pattern in _GENERIC_TITLE_PATTERNS:
        if re.fullmatch(pattern, base):
            return True
    return False


def _looks_like_role_title(title: str) -> bool:
    return bool(_ROLE_TITLE_PATTERN.search(title or ""))


def has_non_job_head_signal(title: str, url: str, description: str) -> bool:
    title = title or ""
    url = url or ""
    title_url = unquote(f"{title} {url}".lower())
    title_url = re.sub(r"[-_/]+", " ", title_url)
    title_lower = title.lower()
    url_lower = url.lower()

    if any(
        re.search(pattern, title_url, re.IGNORECASE)
        for pattern in _NON_JOB_STRONG_PATTERNS
    ):
        return True

    role_title = _looks_like_role_title(title)
    for term in _AMBIGUOUS_NON_JOB_TERMS:
        if role_title:
            break
        if term in title_lower or term in url_lower:
            return True

    desc_head = (description or "")[:1500].lower()
    return any(
        re.search(pattern, desc_head, re.IGNORECASE)
        for pattern in _DESC_NON_JOB_PATTERNS
    )


_URL_JOB_HINTS = (
    "job",
    "vacan",
    "career",
    "recruit",
    "advert",
    "opportun",
    "intern",
    "attach",
    "fellow",
    "employment",
    "position",
    "opening",
)


def _has_url_job_hint(url: str) -> bool:
    lowered = (url or "").lower()
    return any(hint in lowered for hint in _URL_JOB_HINTS)


def count_job_body_signals(text: str) -> int:
    lowered = (text or "").lower()
    if not lowered:
        return 0
    return sum(1 for pattern in _JOB_BODY_PATTERNS if re.search(pattern, lowered))


def looks_like_job_advert(
    url: str,
    title: str,
    description: str,
    *,
    is_doc: bool,
) -> bool:
    """Return True only when there is concrete evidence of a job advert."""
    title = title or ""
    description = (description or "").strip()
    combined = f"{url or ''} {title} {description}"
    if is_spam_content(combined):
        return False
    if has_non_job_head_signal(title, url, description):
        return False

    signals = count_job_body_signals(description)
    title_has_job_term = bool(_JOB_TITLE_PATTERN.search(title))
    url_has_job_term = _has_url_job_hint(url)
    explicit_vacancy = bool(
        _EXPLICIT_VACANCY_PATTERN.search(f"{title} {description[:1500]}")
    )
    generic_title = is_generic_title(title)

    if is_doc:
        if not description or len(description) < 60:
            return False
        if generic_title:
            return (
                signals >= 2
                and explicit_vacancy
                and (title_has_job_term or url_has_job_term)
            )
        if signals >= 2:
            return True
        return signals >= 1 and explicit_vacancy and title_has_job_term

    if not description or len(description) < 60:
        return False
    if generic_title:
        if not (title_has_job_term or url_has_job_term):
            return False
        return signals >= 2 and explicit_vacancy
    if signals >= 2 and (title_has_job_term or url_has_job_term or explicit_vacancy):
        return True
    if signals >= 3 and explicit_vacancy:
        return True
    if signals >= 1 and title_has_job_term and url_has_job_term:
        return True
    return False


def is_document_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return path.endswith(DOCUMENT_EXTENSIONS)


def document_extension(url: str) -> str:
    path = urlparse(url).path.lower()
    for ext in DOCUMENT_EXTENSIONS:
        if path.endswith(ext):
            return ext
    return ""
