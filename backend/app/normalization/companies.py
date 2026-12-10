import re

# Common company suffixes to strip for better matching
COMPANY_SUFFIXES = [
    " ltd",
    " limited",
    " llc",
    " inc",
    " incorporated",
    " pvt",
    " private",
    " group",
    " corp",
    " corporation",
]

COMPANY_PREFIX_PATTERNS = [
    r"^jobs?\s+at\s+",
    r"^vacancies\s+at\s+",
    r"^careers?\s+at\s+",
    r"^job opportunities\s+at\s+",
    r"^current opportunities\s+at\s+",
    r"^positions?\s+at\s+",
    r"^openings?\s+at\s+",
]

COMPANY_ARTIFACT_PATTERNS = [
    r"^read more about this company$",
    r"^company profile$",
    r"^about the company$",
    r"^our vision is to be .+$",
]

# Names that a scraper or upstream source may leave behind when the employer is
# unknown or the text was misread. They must never become a real Organization
# and may be replaced when a better extraction is available.
PLACEHOLDER_COMPANY_NAMES = {
    "",
    "unknown",
    "unknown company",
    "n/a",
    "na",
    "none",
    "null",
    "confidential",
    "undisclosed",
    "various",
    "multiple",
    "several",
    "not specified",
    "not disclosed",
    "private",
    "client",
    "our client",
    "the client",
}

PLACEHOLDER_COMPANY_PREFIXES = (
    "why work at ",
    "why join ",
    "about ",
    "our vision ",
    "the latest recruitment ",
    "collection activities ",
    "company developing ",
    "interviews, and ",
)


def normalize_company_name(raw: str) -> str:
    """
    Standardizes company names by:
    1. Lowercasing
    2. Stripping common suffixes
    3. Trimming whitespace
    """
    if not raw:
        return ""

    # Lowercase and strip whitespace
    name = re.sub(r"\s+", " ", raw.lower()).strip()

    for pattern in COMPANY_ARTIFACT_PATTERNS:
        if re.fullmatch(pattern, name, flags=re.IGNORECASE):
            return ""

    for pattern in COMPANY_PREFIX_PATTERNS:
        name = re.sub(pattern, "", name, flags=re.IGNORECASE)

    # Remove common suffixes
    for suffix in COMPANY_SUFFIXES:
        if name.endswith(suffix):
            name = name[: -len(suffix)].strip()
            break

    # Remove any trailing " & co", " and co"
    name = re.sub(r"\s+(and|&)\s+co\.?$", "", name)
    name = re.sub(r"[^\w\s&+.-]", "", name)
    name = re.sub(r"\s+", " ", name).strip(" .,-")

    if not name:
        return ""

    # Handle known aliases (can be expanded)
    ALIASES = {
        "kcb": "kcb bank",
        "equity": "equity bank",
        "safari com": "safaricom",
        "co-operative bank": "co-op bank",
    }

    if name in ALIASES:
        name = ALIASES[name]

    return name.title()  # Return title case for cleaner storage


# ---------------------------------------------------------------------------
# Company extraction from scraped job titles (AUD-18)
# ---------------------------------------------------------------------------

# Kenyan job boards title posts as "<role> at <company>", optionally with a
# trailing country marker, e.g. "Assistant Finance Officer Job at X – Kenya".
_TITLE_AT_SPLIT = re.compile(r"\s+at\s+", flags=re.IGNORECASE)
_TRAILING_COUNTRY = re.compile(r"\s*[-–—|,(]\s*kenya\s*\)?\s*$", flags=re.IGNORECASE)
_TRAILING_YEAR = re.compile(r"\s*[-–—|,(]?\s*(?:19|20)\d{2}\s*$")
# "... Limited Kenya" is a suffix plus a country marker, unlike the company
# name "Safaricom Kenya".
_TRAILING_COUNTRY_AFTER_SUFFIX = re.compile(
    r"\b(limited|ltd|plc|llc|inc|incorporated)\s+kenya\s*\)?\s*$",
    flags=re.IGNORECASE,
)
_GENERIC_COMPANY = re.compile(
    r"^(a|an|the)\s+(leading|reputable|well[- ]established|growing|reputed|"
    r"top|large|fast[- ]growing|renowned|client|company|organi[sz]ation)\b|"
    r"^(our|my)\s+client\b|^(confidential|undisclosed|various|multiple|"
    r"several|unknown|n/?a)\b",
    flags=re.IGNORECASE,
)


def extract_company_from_title(title: str | None) -> str | None:
    """Return the employer named in a "<role> at <company>" title, if any.

    The result keeps the source casing for display ("Britam", "DIB Bank
    Kenya Limited (DIBBKE)"). Generic placeholders such as "a leading
    company" are rejected so they never become Organization rows.
    """
    if not title:
        return None
    text = re.sub(r"\s+", " ", title).strip()
    parts = _TITLE_AT_SPLIT.split(text)
    if len(parts) < 2:
        return None
    candidate = parts[-1]
    # Listing metadata clings to the tail: "Metrotrans Investment Limited Kenya
    # 2026". Strip the year first so the country marker becomes trailing again.
    candidate = _TRAILING_YEAR.sub("", candidate)
    candidate = _TRAILING_COUNTRY.sub("", candidate)
    candidate = _TRAILING_COUNTRY_AFTER_SUFFIX.sub(r"\1", candidate)
    candidate = candidate.strip(" .,:;-–—|\"'?!")
    if not (2 <= len(candidate) <= 120):
        return None
    if not re.search(r"[A-Za-z]", candidate):
        return None
    if _GENERIC_COMPANY.search(candidate):
        return None
    if candidate.lower().startswith(("http", "www.")):
        return None
    if is_placeholder_company_name(candidate):
        return None
    return candidate


def is_placeholder_company_name(raw: str | None) -> bool:
    """Return True when a company name carries no real employer information.

    Covers explicit placeholders ("Unknown", "Confidential"), generic
    placeholders ("a leading company") and noisy scraped sentences such as
    "Why Work at Haco Industries Kenya Limited?".
    """
    if not raw:
        return True
    name = re.sub(r"\s+", " ", str(raw)).strip()
    lowered = name.lower().rstrip("?!.:;,")
    if lowered in PLACEHOLDER_COMPANY_NAMES:
        return True
    if any(lowered.startswith(prefix) for prefix in PLACEHOLDER_COMPANY_PREFIXES):
        return True
    if _GENERIC_COMPANY.search(name):
        return True
    return not normalize_company_name(name)
