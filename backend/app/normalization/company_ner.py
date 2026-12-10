"""Company extraction for company-first job titles (AUD-22).

Roundup posts such as "Safaricom Jobs 2026 – Explore Career Opportunities" or
"Java House Junior Baker Jobs 2026" name the employer at the start of the
title with no "at" separator. Two strategies, tried in order:

1. Known companies: the title starts with an organization we already have.
2. spaCy NER: entities found in the title and the opening of the description
   decide where the company name ends. A candidate is accepted only if the
   title starts with it, so stray organizations in the body are never used.

Both return ``None`` rather than guess.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Iterable

from .companies import _GENERIC_COMPANY
from .locations import _PLACE_CANON

logger = logging.getLogger(__name__)

_LEGAL_NOISE = re.compile(
    r"\b(limited|ltd|plc|inc|llc|kenya|group|international|company|co)\b"
)
# Organizations commonly tagged in posts that are never the employer.
_DENYLIST = {
    "myjobmag", "runinga", "brightermonday", "jobwebkenya", "fuzu",
    "linkedin", "whatsapp", "facebook", "twitter", "google", "gmail",
    "hr", "ict", "it", "cv", "cpa", "kcse", "kcpe", "knec", "mba", "ngo",
    "phd", "bsc", "msc", "kenya", "government", "county", "university",
}  # fmt: skip
_TITLE_LEAD = re.compile(r"^\s*(?:\d+\s+)?(?:the\s+)?", re.IGNORECASE)
_NER_LABELS = {"ORG", "PERSON", "FAC"}
# NER runs only on roundup-style titles ("<Org> Jobs 2026 ..."): a year plus a
# hiring keyword. Plain role titles ("HEAD CHEF") are often tagged as ORG.
_HIRING_WORDS = (
    r"jobs?|vacanc(?:y|ies)|hiring|recruitment|internships?|careers?|"
    r"opportunit(?:y|ies)|attachments?|positions?|openings?|posts?"
)
_ROUNDUP_YEAR = re.compile(r"\b20\d\d\b")
_ROUNDUP_WORD = re.compile(rf"\b({_HIRING_WORDS})\b", re.IGNORECASE)
_NOT_IN_NAME = re.compile(
    rf"\d|\b({_HIRING_WORDS}|intern|programme|program|trainee|graduate)\b",
    re.IGNORECASE,
)
_MAX_DESC_CHARS = 2000


def _norm(text: str) -> str:
    text = re.sub(r"[’']s\b", "", text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9& ]", " ", text)).strip()


def _core(name: str) -> str:
    return re.sub(r"\s+", " ", _LEGAL_NOISE.sub(" ", _norm(name))).strip()


def _title_body(title: str) -> str:
    return _norm(_TITLE_LEAD.sub("", title or ""))


def _starts_with(title_norm: str, candidate_norm: str) -> bool:
    return (
        bool(candidate_norm)
        and re.match(re.escape(candidate_norm) + r"\b", title_norm) is not None
    )


_ROLE_TAIL = re.compile(
    r"(\s+(junior|senior|assistant|associate|chief|head|lead|principal|"
    r"deputy|acting|graduate|trainee|intern))+$",
    re.IGNORECASE,
)


def _trim_role_tail(name: str) -> str:
    """ "Java House Junior" (NER glued the role) -> "Java House"."""
    return _ROLE_TAIL.sub("", name).strip()


def _acceptable(candidate: str) -> bool:
    core = _core(candidate)
    if len(core) < 3 or not re.search(r"[a-z]", core):
        return False
    if core in _DENYLIST or _norm(candidate) in _PLACE_CANON:
        return False
    if _NOT_IN_NAME.search(candidate):
        return False
    return not _GENERIC_COMPANY.search(candidate.strip())


def match_known_company(title: str | None, known_names: Iterable[str]) -> str | None:
    """Return the known organization the title starts with (longest match)."""
    body = _title_body(title or "")
    if not body:
        return None
    best: tuple[int, str] | None = None
    for name in known_names:
        core = _core(name or "")
        if len(core) < 4 or core in _DENYLIST:
            continue
        if _starts_with(body, core) and (best is None or len(core) > best[0]):
            best = (len(core), name)
    return best[1] if best else None


@lru_cache(maxsize=1)
def _nlp():
    try:
        import spacy

        return spacy.load("en_core_web_sm", disable=["lemmatizer"])
    except Exception:  # model or library missing: NER is simply skipped
        logger.info("spaCy en_core_web_sm unavailable; company NER disabled")
        return None


def ner_available() -> bool:
    return _nlp() is not None


def is_roundup_title(title: str | None) -> bool:
    """True for company-first roundup titles such as "KCB Vacancies 2026"."""
    return bool(title and _ROUNDUP_YEAR.search(title) and _ROUNDUP_WORD.search(title))


_ACRONYM_LEAD = re.compile(rf"^\s*(?:\d+\s+)?([A-Z]{{2,6}})\s+(?i:{_HIRING_WORDS})\b")
_OF_SUFFIX = re.compile(r"^\s+of\s+([A-Z][A-Za-z]+)\b")


def _extend_with_of(title: str, name: str) -> str:
    """ "Engineers Board" + "Engineers Board of Kenya (EBK) ..." -> full name."""
    idx = title.lower().find(name.lower())
    if idx < 0:
        return name
    tail = title[idx + len(name) :]
    m = _OF_SUFFIX.match(tail)
    return f"{name} of {m.group(1)}" if m else name


def extract_company_ner(
    title: str | None, description: str | None = None
) -> str | None:
    """Return the employer named at the start of ``title`` using spaCy NER."""
    body = _title_body(title or "")
    if not body or not is_roundup_title(title):
        return None
    nlp = _nlp()
    if nlp is None:
        return None
    text_title = _TITLE_LEAD.sub("", title or "").strip()
    desc = (description or "")[:_MAX_DESC_CHARS]
    candidates: dict[str, int] = {}
    for doc in nlp.pipe([text_title, desc]):
        for ent in doc.ents:
            if ent.label_ not in _NER_LABELS:
                continue
            name = re.sub(r"^(the)\s+", "", ent.text.strip(), flags=re.IGNORECASE)
            name = re.sub(r"[’']s$", "", name).strip(" .,:;-–—|")
            name = _trim_role_tail(name)
            if _acceptable(name) and _starts_with(body, _norm(name)):
                candidates[name] = candidates.get(name, 0) + 1
    if not candidates:
        acronym = _ACRONYM_LEAD.match(title or "")
        if acronym and _acceptable(acronym.group(1)):
            return acronym.group(1)
        return None
    # Prefer names confirmed in both title and description, then the longest.
    best = max(candidates, key=lambda n: (candidates[n], len(n)))
    return _extend_with_of(text_title, best)
