"""Source-agnostic entity extraction for scraped job posts (AUD-26).

The extractor is deterministic and dependency-free: title patterns, labelled
description lines, legal-suffix company lines and a Kenyan place gazetteer.
Every result carries a value, confidence and the evidence text it came from,
so the pipeline stays auditable and works the same for every source.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from .companies import (
    extract_company_from_title,
    is_placeholder_company_name,
)
from .company_ner import (
    extract_company_ner,
    is_roundup_title,
    match_known_company,
)
from .locations import (
    extract_location_raw,
    extract_place_mention,
    normalize_location,
)
from .text_segmentation import segment_glued_fields

MAX_COMPANY_LENGTH = 120
MAX_LINE_LENGTH = 100

_LABELLED_COMPANY = re.compile(
    r"(?:^|\n)\s*"
    r"(?:company|employer|organization|organisation|hiring\s+company|"
    r"client\s+company)\s*[:\-–]\s*"
    r"([^\n|;]{2,120})",
    flags=re.IGNORECASE,
)

_COMPANY_SUFFIX = re.compile(
    r"\b(?:limited|ltd|plc|llc|inc|incorporated|corp|corporation|"
    r"company|co\.|group|holdings|bank|sacco|university|college|"
    r"polytechnic|institute|commission|authority|council|ministry|"
    r"department|agency|foundation|trust|association|cooperative|"
    r"co-operative|hospital|school|academy|international|"
    r"organisation|organization)\b",
    flags=re.IGNORECASE,
)

_LINE_NOISE_START = re.compile(
    r"^(?:we|our|the|this|that|you|your|apply|applications?|jobs?|"
    r"vacanc(?:y|ies)|careers?|position|role|requirements?|"
    r"responsibilities|about\s+us|why\s+work)\b",
    flags=re.IGNORECASE,
)

# A "Key: value" metadata line is never itself an employer name, even if its
# value contains words such as "operations" or "department".
_FIELD_HEADER_LINE = re.compile(
    r"^(?:company|employer|organization|organisation|department|division|"
    r"job\s+title|title|position|reports\s+to|job\s+category|industry|"
    r"job\s+type|employment\s+type|location|state|country|salary|"
    r"deadline|qualifications?|experience|job\s+descriptions?|"
    r"job\s+summary|job\s+purpose|responsibilities)\s*:",
    flags=re.IGNORECASE,
)

_COMPANY_CLEAN_PREFIX = re.compile(
    r"^(?:why\s+work\s+at|why\s+join|about)\s+",
    flags=re.IGNORECASE,
)

_TRAILING_SENTENCE = re.compile(r"\.$")

_LOCATION_PHRASE = re.compile(
    r"\b(?:based|located|operating|operates|stationed|head\s*office|"
    r"headquarters|office)\s+(?:in|at)\s+([^\n.;|]{2,60})",
    flags=re.IGNORECASE,
)

_SENTENCE_SUFFIXES = re.compile(r"\b(?:ltd|limited|inc|plc|co)\.$", re.IGNORECASE)

# "10 Government Agencies ...", "Multiple Vacancies ...": a roundup that names
# several employers rather than one.
_MULTI_EMPLOYER_TITLE = re.compile(
    r"^\s*(?:\d{2,}|multiple|several|various)\b", flags=re.IGNORECASE
)

# A short line that names an employer or a field, not a duty station, even if it
# contains a place word ("Company: Machakos County Public Service Board").
_ORG_LINE = re.compile(
    r"^(?:company|employer|organization|organisation|client|job\s+title|"
    r"position|department|reports\s+to|industry|job\s+category)\b"
    r"|\b(?:limited|ltd|plc|board|authority|university|college|polytechnic|"
    r"institute|bank|sacco|group|holdings|agency|commission|ministry|"
    r"foundation|trust|association|cooperative)\b",
    flags=re.IGNORECASE,
)


def _clean_candidate(raw: str | None) -> str | None:
    if not raw:
        return None
    text = re.sub(r"\s+", " ", str(raw)).strip(" \t.,:;|-\u2013\u2014\"'?!")
    text = _COMPANY_CLEAN_PREFIX.sub("", text).strip()
    if not (2 <= len(text) <= MAX_COMPANY_LENGTH):
        return None
    if not re.search(r"[A-Za-z]", text):
        return None
    # Joined prose ("potential.Working closely...") and bullet fragments are
    # never a company name; a trailing legal abbreviation such as "Ltd." is.
    if re.search(r"[!?;\u2022]|\.\S", text):
        return None
    if re.search(r"[<>{}@]|https?://|www\.", text, flags=re.IGNORECASE):
        return None
    if len(text.split()) > 9:
        return None
    if text.endswith(".") and not _SENTENCE_SUFFIXES.search(text):
        return None
    if is_placeholder_company_name(text):
        return None
    return text


def _value_pattern(value: str) -> re.Pattern[str] | None:
    tokens = [re.escape(part) for part in re.split(r"\s+", value.strip()) if part]
    if not tokens:
        return None
    return re.compile(r"\s+".join(tokens), flags=re.IGNORECASE)


def _find_value_span(
    text: str | None,
    value: str | None,
    start: int = 0,
    end: int | None = None,
    *,
    prefer_last: bool = False,
) -> tuple[int, int] | None:
    """Locate ``value`` in ``text``, tolerating whitespace normalisation."""
    if not text or not value:
        return None
    pattern = _value_pattern(value)
    if pattern is None:
        return None
    end = len(text) if end is None else min(end, len(text))
    matches = list(pattern.finditer(text, start, end))
    if not matches:
        return None
    match = matches[-1] if prefer_last else matches[0]
    return match.start(), match.end()


def _line_entries(text: str, trim_chars: str = " \t-*•|") -> list[tuple[int, str, str]]:
    """Return (offset, raw line, stripped line) for each non-empty line."""
    entries: list[tuple[int, str, str]] = []
    for match in re.finditer(r"[^\r\n]+", text):
        raw_line = match.group(0)
        stripped = raw_line.strip(trim_chars)
        if stripped:
            entries.append((match.start(), raw_line, stripped))
    return entries


def _company_from_labelled_lines(description: str) -> Dict[str, Any] | None:
    if not description:
        return None
    for match in _LABELLED_COMPANY.finditer(description):
        candidate = _clean_candidate(match.group(1))
        if candidate:
            span = _find_value_span(
                description, candidate, match.start(1), match.end(1)
            ) or _find_value_span(description, candidate)
            return {
                "value": candidate,
                "confidence": 0.75,
                "evidence": match.group(0).strip(),
                "source": "labelled_description",
                "field": "description",
                "start": span[0] if span else None,
                "end": span[1] if span else None,
            }
    return None


def _company_from_suffix_lines(description: str) -> Dict[str, Any] | None:
    """Find employer-shaped lines such as "Equity Bank Kenya Limited".

    Only short, standalone lines with a legal/institutional suffix qualify, so
    prose that happens to mention a ministry or bank is not stored as employer.
    """
    if not description:
        return None
    checked = 0
    for line_start, raw_line, line in _line_entries(description):
        checked += 1
        if checked > 30:
            break
        if len(line) > MAX_LINE_LENGTH or len(line.split()) > 8:
            continue
        if _LINE_NOISE_START.match(line) or _FIELD_HEADER_LINE.match(line):
            continue
        # A suffix anywhere in a sentence is not an employer line: require it
        # near the end of a short line, and reject comma-list prose.
        suffix = _COMPANY_SUFFIX.search(line)
        if suffix is None or suffix.start() < len(line) - 30:
            continue
        if re.search(r",\s+[a-z]|\band\s+[a-z]", line):
            continue
        candidate = _clean_candidate(line)
        if candidate:
            candidate = re.sub(r"^the\s+", "", candidate).strip()
            span = _find_value_span(description, candidate, line_start) or (
                _find_value_span(description, candidate)
            )
            return {
                "value": candidate,
                "confidence": 0.62,
                "evidence": line,
                "source": "suffix_line",
                "field": "description",
                "start": span[0] if span else None,
                "end": span[1] if span else None,
            }
    return None


def extract_company_detailed(
    title: str | None,
    description: str | None = None,
    known_orgs: tuple[str, ...] | list[str] = (),
) -> Dict[str, Any] | None:
    """Return the best employer guess for a job post, with evidence.

    Order: "<role> at <company>" in the title, a known organization the title
    starts with, spaCy NER on company-first roundup titles, explicit
    "Company:" style lines, then a short standalone line carrying a legal or
    institutional suffix.

    Glued descriptions are segmented first (AUD-27), so returned span offsets
    refer to the segmented description rather than the stored raw text.
    """
    description = segment_glued_fields(description)
    from_title = extract_company_from_title(title)
    if from_title:
        span = _find_value_span(title, from_title, prefer_last=True)
        return {
            "value": from_title,
            "confidence": 0.8,
            "evidence": title or "",
            "source": "title_at_pattern",
            "field": "title",
            "start": span[0] if span else None,
            "end": span[1] if span else None,
        }

    if known_orgs:
        known = match_known_company(title, known_orgs)
        if known:
            span = _find_value_span(title, known)
            return {
                "value": known,
                "confidence": 0.78,
                "evidence": title or "",
                "source": "known_org_prefix",
                "field": "title",
                "start": span[0] if span else None,
                "end": span[1] if span else None,
            }

    if is_roundup_title(title):
        ner = extract_company_ner(title, description)
        if ner:
            span = _find_value_span(title, ner)
            return {
                "value": ner,
                "confidence": 0.7,
                "evidence": title or "",
                "source": "roundup_ner",
                "field": "title",
                "start": span[0] if span else None,
                "end": span[1] if span else None,
            }

    # A count-led roundup aggregates many employers ("10 Government Agencies
    # with Open Job ... Opportunities"); its description names the publisher
    # and a list, so one description line would be an arbitrary guess (AUD-30).
    if is_roundup_title(title) and _MULTI_EMPLOYER_TITLE.match(title or ""):
        return None

    labelled = _company_from_labelled_lines(description or "")
    if labelled:
        return labelled

    suffix = _company_from_suffix_lines(description or "")
    return suffix if suffix else None


def _location_evidence(
    title: str | None, description: str | None, value: str
) -> Dict[str, Any] | None:
    """Find the text, source field and span that support a location value.

    Evidence, field and offsets must describe the same occurrence: a
    description line cannot be paired with a title span. Evidence must always
    contain the value it supports (AUD-29); when no line or title segment
    does, a bounded window around the match is returned, and a value that
    appears nowhere yields ``None`` so the caller drops it.
    """
    lowered = (value or "").lower()
    if not lowered:
        return None
    if description:
        for line_start, raw_line, stripped in _line_entries(description):
            if len(stripped) > 120:
                continue
            span = _find_value_span(raw_line, value)
            if span is None:
                continue
            return {
                "evidence": stripped,
                "source": "description_line",
                "field": "description",
                "start": line_start + span[0],
                "end": line_start + span[1],
            }
    role_part = re.split(r"\s+at\s+", title or "", flags=re.IGNORECASE)[0]
    title_span = _find_value_span(role_part, value)
    if title_span is not None:
        return {
            "evidence": role_part.strip(),
            "source": "title",
            "field": "title",
            "start": title_span[0],
            "end": title_span[1],
        }
    for field, text in (("description", description), ("title", title)):
        if not text:
            continue
        span = _find_value_span(text, value)
        if span is not None:
            start = max(0, span[0] - 40)
            end = min(len(text), span[1] + 40)
            window = " ".join(text[start:end].split()).strip()
            return {
                "evidence": window,
                "source": field,
                "field": field,
                "start": span[0],
                "end": span[1],
            }
    return None


def _location_from_phrase(description: str) -> Dict[str, Any] | None:
    """Read job-ad phrases such as "based in Nairobi" or "operates in Kisii"."""
    if not description:
        return None
    for match in _LOCATION_PHRASE.finditer(description):
        window = match.group(1).strip()
        place = extract_place_mention(window)
        if place:
            span = _find_value_span(description, place, match.start(), match.end())
            if span is None:
                continue
            evidence = " ".join(match.group(0).split())
            return {
                "value": place,
                "evidence": evidence,
                "source": "location_phrase",
                "field": "description",
                "start": span[0],
                "end": span[1],
            }
    return None


def _location_from_short_line(description: str) -> Dict[str, Any] | None:
    """Read a standalone place line such as "Nairobi, Kenya".

    Prose lines are ignored: the line must be short, must contain no sentence
    punctuation beyond a comma/county marker, and must resolve to a known place.
    """
    if not description:
        return None
    checked = 0
    for line_start, raw_line, stripped in _line_entries(description, " \t-*•|:"):
        checked += 1
        if checked > 25:
            break
        if len(stripped) > 60 or "  " in stripped:
            continue
        if re.search(r"[.!?;]", stripped):
            continue
        if _ORG_LINE.search(stripped):
            continue
        place = extract_location_raw(stripped, None)
        if place:
            span = _find_value_span(raw_line, place)
            if span is None:
                continue
            return {
                "value": place,
                "evidence": stripped,
                "source": "description_place_line",
                "field": "description",
                "start": line_start + span[0],
                "end": line_start + span[1],
            }
    return None


def extract_location_detailed(
    title: str | None, description: str | None = None
) -> Dict[str, Any] | None:
    """Return a known Kenyan place (or "Remote") with confidence and evidence.

    Glued descriptions are segmented first (AUD-27); span offsets refer to the
    segmented description.
    """
    description = segment_glued_fields(description)
    value = extract_location_raw(title, description)
    if not value:
        phrase = _location_from_phrase(description or "")
        if phrase:
            city, region, country = normalize_location(phrase["value"])
            return {
                **phrase,
                "confidence": 0.65,
                "city": city,
                "region": region,
                "country": country,
            }
        fallback = _location_from_short_line(description or "")
        if not fallback:
            return None
        city, region, country = normalize_location(fallback["value"])
        return {
            **fallback,
            "confidence": 0.6,
            "city": city,
            "region": region,
            "country": country,
        }

    support = _location_evidence(title, description, value)
    if support is None:
        return None
    confidence = {
        "description_line": 0.9,
        "description": 0.75,
        "title": 0.8,
    }.get(support["source"], 0.7)
    city, region, country = normalize_location(value)
    return {
        "value": value,
        "confidence": confidence,
        **support,
        "city": city,
        "region": region,
        "country": country,
    }


def extract_job_entities(
    title: str | None,
    description: str | None = None,
    known_orgs: tuple[str, ...] | list[str] = (),
) -> tuple[Dict[str, Any] | None, Dict[str, Any] | None]:
    """Extract employer and location from a post, with spans for evaluation."""
    return (
        extract_company_detailed(title, description, known_orgs=known_orgs),
        extract_location_detailed(title, description),
    )
