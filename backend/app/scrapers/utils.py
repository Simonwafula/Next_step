import logging
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from ratelimit import limits, sleep_and_retry
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import REQUESTS_PER_MINUTE
from .vacancy import myjobmag_application

ONE_MINUTE = 60

# Links that look like "apply" but leave the job (social sharing etc.).
_APPLY_SKIP_TEXT = re.compile(
    r"share|tweet|whatsapp|facebook|linkedin|instagram|print|email this",
    flags=re.IGNORECASE,
)
_APPLY_TEXT = re.compile(r"\bapply\b|\bapplication\b", flags=re.IGNORECASE)
# Outside the job's own content block (sidebars, "related jobs" lists) only a
# bare apply button can refer to this job; "Apply for Accountant Job at X" is
# a link to a different post.
_BARE_APPLY_TEXT = re.compile(
    r"^(?:click\s+here\s+to\s+)?apply(?:\s+(?:now|here|online|today))?"
    r"(?:\s+for\s+this\s+(?:job|position|role|vacancy))?[\s.!:>»→]*$",
    flags=re.IGNORECASE,
)
_APPLY_SKIP_HOSTS = (
    "facebook.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "instagram.com",
    "whatsapp.com",
    "t.me",
    "youtube.com",
)


def extract_application_url(
    html: str,
    page_url: str,
    content_selector: str | None = None,
) -> str | None:
    """Return the destination of an "Apply" link on a job detail page.

    Links inside ``content_selector`` win. Elsewhere on the page only a bare
    "Apply now"-style button counts, so a sidebar link to another job is never
    taken. Only real http(s) destinations are returned, and sharing links are
    skipped.
    The link is not followed; the API redirects to it later.
    """
    if not html:
        return None

    soup = BeautifulSoup(html, "html.parser")
    if urlparse(page_url).netloc.lower() in {"myjobmag.co.ke", "www.myjobmag.co.ke"}:
        return myjobmag_application(soup, page_url)
    # (scope, bare_only): the content block accepts any apply link; the rest
    # of the page only bare apply buttons.
    scopes: list[tuple[object, bool]] = []
    if content_selector:
        node = soup.select_one(content_selector)
        if node is not None:
            scopes.append((node, False))
    scopes.append((soup, bool(content_selector)))

    page_key = page_url.split("#")[0].rstrip("/")
    page_host = urlparse(page_url).netloc.lower().removeprefix("www.")
    best: tuple[int, str] | None = None

    for scope, bare_only in scopes:
        for anchor in scope.find_all("a", href=True):
            text = " ".join(anchor.get_text(" ", strip=True).split())
            if not text or not _APPLY_TEXT.search(text):
                continue
            if bare_only and not _BARE_APPLY_TEXT.match(text):
                continue
            if _APPLY_SKIP_TEXT.search(text):
                continue

            href = (anchor.get("href") or "").strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                continue

            url = urljoin(page_url, href)
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"}:
                continue
            host = parsed.netloc.lower().removeprefix("www.")
            if any(
                host == skip or host.endswith(f".{skip}") for skip in _APPLY_SKIP_HOSTS
            ):
                continue
            if url.split("#")[0].rstrip("/") == page_key:
                continue

            score = 0
            if "apply" in text.lower():
                score += 3
            if "application" in text.lower():
                score += 2
            if host != page_host:
                score += 1
            if best is None or score > best[0]:
                best = (score, url)
        if best is not None:
            break

    return best[1] if best else None


def get_session(retries: int = 3, backoff: float = 0.3) -> requests.Session:
    """
    Build a requests.Session with retry logic.
    """
    session = requests.Session()
    retry_strategy = Retry(
        total=retries, backoff_factor=backoff, status_forcelist=[500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


@sleep_and_retry
@limits(calls=REQUESTS_PER_MINUTE, period=ONE_MINUTE)
def rate_limited_get(
    session: requests.Session, url: str, **kwargs
) -> requests.Response:
    """
    Perform a GET request using the provided session, obeying rate limits.
    Raises HTTPError on non-200.
    """
    logging.info(f"GET {url}")
    response = session.get(url, **kwargs)
    response.raise_for_status()
    time.sleep(0.05)
    return response


def detect_last_page(html: str, pagination_selector: str) -> int:
    """
    Parse page-1 HTML to find the maximum page number via CSS selector.
    Returns 1 if parsing fails or no pages found.
    """
    soup = BeautifulSoup(html, "html.parser")
    anchors = soup.select(pagination_selector)
    page_numbers = []
    for a in anchors:
        href = a.get("href", "")
        m = re.search(r"(?:[?&/]p(?:age)?=)(\d+)", href)
        if m:
            try:
                page_numbers.append(int(m.group(1)))
            except ValueError:
                continue
    last = max(page_numbers) if page_numbers else 1
    logging.info(f"Detected last page = {last}")
    return last
