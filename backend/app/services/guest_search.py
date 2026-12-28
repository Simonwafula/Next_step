"""Interpret explicit role, skill and place evidence for public job search."""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import case, func, or_

from ..db.models import JobPost, Location
from ..normalization.locations import extract_location_raw
from ..normalization.titles import DEGREE_TO_CAREERS


def _skill_pattern():
    path = Path(__file__).parents[1] / "normalization" / "skill_mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))
    names = {
        value for key, value in mapping["aliases"].items() if not key.startswith("_")
    }
    names.update(item["name"] for item in mapping["custom_skills"])
    names.update(["CPA", "ACCA", "HRIS", "DHIS2", "Moodle", "QuickBooks", "SAP"])
    terms = sorted((n for n in names if len(n) >= 2), key=lambda n: (-len(n), n))
    return re.compile(
        r"(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)", re.I
    )


_SKILL = _skill_pattern()
_DEGREES = sorted(DEGREE_TO_CAREERS, key=len, reverse=True)
_FILLER = re.compile(r"\b(?:and|with|using|in|based in|jobs?|skills?|near)\b", re.I)


def _clean(text):
    return " ".join(_FILLER.sub(" ", text).strip(" ,;+").split()).strip(" ,;+")


def _pattern(term):
    # SQLite (Python re) and PostgreSQL use different word-boundary syntax.
    return r"(^|[^a-z0-9_])" + re.escape(term.lower()) + r"([^a-z0-9_]|$)"


def _contains(columns, term):
    return or_(*(func.lower(col).regexp_match(_pattern(term)) for col in columns))


ADVERT_DESCRIPTION = func.coalesce(JobPost.description_clean, JobPost.description_raw)
_ADVERT = (JobPost.title_raw, ADVERT_DESCRIPTION, JobPost.requirements_raw)
_PLACES = (Location.city, Location.region, Location.raw)


@dataclass(frozen=True)
class Preferences:
    keyword: str
    skills: tuple[str, ...]
    place: str | None

    def ordering(self):
        order = []
        if self.place:
            order.append(case((_contains(_PLACES, self.place), 1), else_=0).desc())
        if self.skills:
            hits = [case((_contains(_ADVERT, s), 1), else_=0) for s in self.skills]
            order.append(sum(hits).desc())
        return order

    def skill_filter(self):
        return or_(*(_contains(_ADVERT, skill) for skill in self.skills))


def preferences(query, degree=None, explicit_place=None):
    text = query.strip()
    if not text:
        return Preferences("", (), None)
    if degree:
        subject = next(
            (d for d in _DEGREES if re.search(r"\b" + re.escape(d) + r"\b", degree)),
            degree,
        )
        text = re.sub(re.escape(subject), " ", text, count=1, flags=re.I)
        text = re.sub(
            r"\b(i studied|degree|graduate|background in)\b", " ", text, flags=re.I
        )
    inferred = extract_location_raw(text)
    if inferred:
        text = re.sub(
            re.escape(inferred).replace(r"\ ", r"[\s-]+"),
            " ",
            text,
            count=1,
            flags=re.I,
        )
    # Keep unrecognised comma-delimited qualifications as literal preferences.
    qualified = re.search(r"\b(with|using)\b", text, re.I)
    if not (degree or inferred or qualified or "," in text or ";" in text):
        return Preferences(text, (), None)
    chunks = [part for part in map(_clean, re.split("[,;]", text)) if part]
    primary = "" if degree or not chunks else chunks.pop(0)
    skills = []
    for part in chunks:
        found = _SKILL.findall(part)
        skills.extend(found or [part])
    if primary:
        found = _SKILL.findall(primary)
        remainder = _clean(_SKILL.sub(" ", primary))
        if found and (
            not remainder or qualified or primary.lower().endswith(found[-1].lower())
        ):
            skills.extend(found)
            primary = remainder
        elif not inferred and not skills:
            primary = query.strip()
    skills = tuple(dict.fromkeys(s.lower() for s in skills if len(s) <= 64))[:6]
    return Preferences(primary, skills, None if explicit_place else inferred)


def match_reason(job, loc, intent, career=None):
    """Use only text in this advert or its recorded duty station."""
    description = getattr(job, "description_clean", None)
    advert = "\n".join(
        value or ""
        for value in (
            job.title_raw,
            description if description is not None else job.description_raw,
            job.requirements_raw,
        )
    )
    facts = []
    for term in intent.skills or (intent.keyword,):
        if not term or len(term) > 80:
            continue
        hit = re.search(r"(?<!\w)(" + re.escape(term) + r")(?!\w)", advert, re.I)
        if hit:
            facts.append(f"Lists {hit[1]}")
            break
    place = (loc.city or loc.region) if loc else None
    if place and place.strip().lower() not in {"unknown", "unspecified", "kenya"}:
        if place.lower() == "remote":
            facts.append("remote role")
        else:
            facts.append(f"based in {place}")
    if not facts and career:
        return f"Role matches {career.title()}"
    if not facts:
        return None
    result = " · ".join(facts)
    return result[0].upper() + result[1:]


def publication_date(entity):
    """Preserve the publisher's calendar day, never substitute the crawl date."""
    data = getattr(entity, "entities", None)
    if isinstance(data, dict):
        for field in ("published_at", "datePosted", "posted_date", "posted_at"):
            value = data.get(field)
            if isinstance(value, str):
                try:
                    return (
                        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
                        .date()
                        .isoformat()
                    )
                except ValueError:
                    continue
    return None
