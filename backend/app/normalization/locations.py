import re

from .text_segmentation import segment_glued_fields

# Kenya-specific location mappings (main cities and counties)
KENYA_LOCATIONS = {
    "nairobi": [
        "nairobi",
        "westlands",
        "upper hill",
        "kilimani",
        "karen",
        "cbd",
        "embarkasi",
    ],
    "mombasa": ["mombasa", "nyali", "likoni"],
    "kisumu": ["kisumu"],
    "nakuru": ["nakuru", "naivasha"],
    "eldoret": ["eldoret", "uasin gishu"],
    "thika": ["thika"],
    "kiambu": ["kiambu"],
    "machakos": ["machakos"],
    "remote": ["remote", "work from home", "anywhere"],
}

GLOBAL_LOCATION_PATTERNS = {
    "Global": ["global", "worldwide"],
    "International": ["international", "multiple countries", "multinational"],
}


# Towns in KENYA_TOWNS map to the county that contains them, so a town keeps
# its county in `region` instead of repeating itself ("Thika", "Thika").
TOWN_COUNTY = {
    "eldoret": "Uasin Gishu",
    "thika": "Kiambu",
    "naivasha": "Nakuru",
    "malindi": "Kilifi",
    "kitale": "Trans Nzoia",
    "nanyuki": "Laikipia",
    "kakuma": "Turkana",
    "dadaab": "Garissa",
    "lodwar": "Turkana",
    "moyale": "Marsabit",
    "voi": "Taita Taveta",
    "ruiru": "Kiambu",
    "athi river": "Machakos",
    "kerugoya": "Kirinyaga",
    "watamu": "Kilifi",
    "diani": "Kwale",
    "ukunda": "Kwale",
    "kilimani": "Nairobi",
    "westlands": "Nairobi",
    "upper hill": "Nairobi",
    "karen": "Nairobi",
    "mlolongo": "Machakos",
    "syokimau": "Machakos",
    "kitengela": "Kajiado",
    "juja": "Kiambu",
    "limuru": "Kiambu",
}


def normalize_location(raw: str) -> tuple[str, str, str]:
    """
    Normalizes location string to (city, region, country).
    Default country is Kenya if not specified.
    """
    if not raw:
        return (None, None, "Kenya")

    r = re.sub(r"\s+", " ", raw.lower()).strip()
    r = re.sub(r"\bstate\b", "", r).strip()
    r = re.sub(r"\s+", " ", r)

    if re.search(r"\b(?:remote|work\s+from\s+home|anywhere)\b", r):
        return ("Remote", "Remote", "Kenya")

    # Counties and towns are canonicalised before the legacy alias table, so
    # "Kiambu" stays Kiambu and "Thika" records Kiambu as its region.
    place = extract_place_mention(raw)
    if place:
        county = TOWN_COUNTY.get(place.lower())
        if county:
            return (place, county, "Kenya")
        return (place, place, "Kenya")

    # Alias table for spellings and neighbourhoods outside the gazetteer.
    for canon, patterns in KENYA_LOCATIONS.items():
        if any(p in r for p in patterns):
            if canon == "remote":
                return ("Remote", "Remote", "Kenya")
            county = TOWN_COUNTY.get(canon.lower())
            if county:
                return (canon.title(), county, "Kenya")
            return (canon.title(), canon.title(), "Kenya")

    for canon, patterns in GLOBAL_LOCATION_PATTERNS.items():
        if any(p in r for p in patterns):
            return (canon, canon, None)

    # Fallback to basic cleaning
    cleaned = re.sub(r"[^a-z\s,]", "", r).strip()
    parts = [p.strip().title() for p in cleaned.split(",")]

    if len(parts) >= 2:
        return (parts[0], parts[1], "Kenya")
    elif len(parts) == 1:
        return (parts[0], parts[0], "Kenya")

    return (None, None, "Kenya")


# ---------------------------------------------------------------------------
# Location extraction from scraped titles and descriptions (AUD-18)
# ---------------------------------------------------------------------------

# The 47 counties plus frequently posted towns. Matching is restricted to this
# list so free text never becomes a bogus Location row.
KENYA_COUNTIES = [
    "Mombasa", "Kwale", "Kilifi", "Tana River", "Lamu", "Taita Taveta",
    "Garissa", "Wajir", "Mandera", "Marsabit", "Isiolo", "Meru",
    "Tharaka Nithi", "Embu", "Kitui", "Machakos", "Makueni", "Nyandarua",
    "Nyeri", "Kirinyaga", "Murang'a", "Kiambu", "Turkana", "West Pokot",
    "Samburu", "Trans Nzoia", "Uasin Gishu", "Elgeyo Marakwet", "Nandi",
    "Baringo", "Laikipia", "Nakuru", "Narok", "Kajiado", "Kericho", "Bomet",
    "Kakamega", "Vihiga", "Bungoma", "Busia", "Siaya", "Kisumu", "Homa Bay",
    "Migori", "Kisii", "Nyamira", "Nairobi",
]  # fmt: skip
KENYA_TOWNS = [
    "Eldoret", "Thika", "Naivasha", "Malindi", "Kitale", "Nanyuki", "Kakuma",
    "Dadaab", "Lodwar", "Moyale", "Voi", "Ruiru", "Athi River", "Kerugoya",
    "Watamu", "Diani", "Ukunda", "Kilimani", "Westlands", "Upper Hill",
    "Karen", "Mlolongo", "Syokimau", "Kitengela", "Juja", "Limuru",
]  # fmt: skip

_PLACE_PATTERN = re.compile(
    r"\b("
    + "|".join(
        re.escape(p).replace("\\ ", r"[\s-]+")
        for p in sorted(KENYA_COUNTIES + KENYA_TOWNS, key=len, reverse=True)
    )
    + r"|remote)\b",
    flags=re.IGNORECASE,
)
_PLACE_CANON = {p.lower(): p for p in KENYA_COUNTIES + KENYA_TOWNS}
_LABELLED_LOCATION = re.compile(
    r"(?:job\s+location|work\s+location|duty\s+station|work\s+station|"
    r"location|based\s+in)\s*[:\-–]\s*([^\n|;]{2,80})",
    flags=re.IGNORECASE,
)


def _canonical_place(match: str) -> str:
    key = re.sub(r"[\s-]+", " ", match.strip().lower())
    if key == "remote":
        return "Remote"
    return _PLACE_CANON.get(key, match.strip().title())


def extract_place_mention(text: str | None) -> str | None:
    """Return the first known Kenyan place mentioned anywhere in short text.

    Callers pass a bounded window (a labelled line or a phrase such as
    "operates in Kisii County"), never a whole prose block.
    """
    if not text:
        return None
    match = _PLACE_PATTERN.search(text)
    if not match:
        return None
    return _canonical_place(match.group(1))


def extract_location_raw(
    title: str | None, description: str | None = None
) -> str | None:
    """Return a known Kenyan place (or "Remote") for a scraped job, if stated.

    The role part of the title ("Coordinator – Moyale at Save the Children")
    takes precedence because a specific title is more job-specific than the
    source's generic metadata (jobwebkenya titles "Moyale" but labels every
    post "State: Nairobi"). Then the description's labelled lines
    ("Location: Nairobi"). The employer part of the title is ignored so
    "Careers at University of Nairobi" does not imply a duty station.
    """
    description = segment_glued_fields(description)

    role_part = re.split(r"\s+at\s+", title or "", flags=re.IGNORECASE)[0]
    found = _PLACE_PATTERN.search(role_part)
    if found:
        return _canonical_place(found.group(1))

    for labelled in _LABELLED_LOCATION.findall(description or "")[:3]:
        found = _PLACE_PATTERN.search(labelled)
        if found:
            return _canonical_place(found.group(1))
    return None
