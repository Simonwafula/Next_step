"""One destination policy for search results and the public redirect."""

from urllib.parse import urlsplit


def _http_url(value):
    if not value or "\\" in value or any(c.isspace() or ord(c) < 32 for c in value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return None
        if parts.username is not None or parts.password is not None:
            return None
        if parts.port == 0:
            return None
    except ValueError:
        return None
    return value


def listing_url(source_url, url):
    """Return only a validated listing destination."""
    return _http_url(source_url) or _http_url(url)


def _destination_key(url):
    parts = urlsplit(url)
    return parts.netloc.lower(), parts.path.rstrip("/"), parts.query


def destination(job):
    """Ingestion often copies the listing URL into application_url."""
    if getattr(job, "expiry_observed_at", None) is not None:
        return None, None
    listing = listing_url(job.source_url, job.url)
    form = _http_url(job.application_url)
    if form and (not listing or _destination_key(form) != _destination_key(listing)):
        return form, "apply"
    if getattr(job, "directory_observed_at", None) and listing == job.url:
        return None, None
    if listing:
        return listing, "listing"
    return None, None


def link_fields(job):
    url, action = destination(job)
    return {
        "source_url": listing_url(job.source_url, job.url),
        "application_url": url if action == "apply" else None,
        "apply_url": f"/r/apply/{job.id}" if url else None,
        "action": action,
    }
