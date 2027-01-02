"""Role-section skill extraction (EXTRACT-04).

Vacancy pages mix the role with publisher and employer copy. Extracting from
the whole page tags the applicant with skills the advert never asks for, such
as "sales" or "marketing" from an "About us" paragraph. This module splits a
description into labelled sections, keeps duties and requirements, and runs
the existing extractor on those spans only.

Every returned skill keeps its evidence, its offsets in the original text, its
section and whether it is required or preferred. Skills that the full page
would tag but the role sections do not are reported as excluded, not dropped
silently. Everything is deterministic: the heading vocabulary, boilerplate
phrases and preferred markers are fixed lists.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from .skills import SKILL_PATTERNS, extract_skills_detailed
from .vacancy import COMPANY_ABOUT, VACANCY_HEADINGS, heading_variants

ROLE_KINDS = frozenset({"overview", "duties", "requirements", "preferred", "role"})

_HEADING_KINDS: Dict[str, str] = {}


def _register(kind: str, headings: Tuple[str, ...]) -> None:
    for heading in headings:
        _HEADING_KINDS[heading] = kind


_register(
    "duties",
    (
        "responsibilities",
        "key responsibilities",
        "main responsibilities",
        "duties",
        "key duties",
        "main duties",
        "description of duties",
        "job description",
        "what you will do",
        "your role",
        "key tasks",
        "main tasks",
    ),
)
_register(
    "requirements",
    (
        "requirements",
        "requirement",
        "key requirements",
        "minimum requirements",
        "qualifications",
        "qualification",
        "minimum qualifications",
        "requirements and qualifications",
        "qualifications and requirements",
        "experience and qualifications",
        "selection criteria",
        "person specification",
        "candidate profile",
        "what we are looking for",
        "what you bring",
        "skills and experience",
        "experience and skills",
        "skills",
        "experience",
    ),
)
_register(
    "role",
    (
        "job descriptions & requirements",
        "job description & requirements",
        "job descriptions and requirements",
        "job description and requirements",
    ),
)
_register(
    "company",
    (
        "about us",
        "about the company",
        "about the employer",
        "about the organisation",
        "about the organization",
        "who we are",
        "our company",
        "company profile",
        "company overview",
        "why work at",
        "why join us",
        "why work with us",
        "our client",
        "our clients",
    ),
)
_register(
    "site",
    (
        "how to apply",
        "application",
        "application procedure",
        "application process",
        "method of application",
        "apply now",
        "apply here",
        "apply by",
        "closing date",
        "deadline",
        "disclaimer",
        "job alert",
        "job alerts",
        "featured jobs",
        "related jobs",
        "similar jobs",
        "share this job",
        "cv matching",
        "upload your cv",
        "report this job",
    ),
)

# Recognise the same role boundaries the ingestion parser uses.
for _kind, _audit_kind in (
    ("overview", "overview"),
    ("duties", "duties"),
    ("required", "requirements"),
    ("skills", "requirements"),
    ("preferred", "preferred"),
    ("ignore", "site"),
):
    for _heading in VACANCY_HEADINGS[_kind]:
        for _variant in heading_variants(_heading):
            _HEADING_KINDS.setdefault(_variant, _audit_kind)

_HEADING_ALT = "|".join(
    re.escape(h) for h in sorted(_HEADING_KINDS, key=len, reverse=True)
)
_LINE_PREFIX = re.compile(r"^[ \t#*•\-]*")
_STANDALONE = re.compile(rf"(?P<h>{_HEADING_ALT})\s*:?\s*$", re.IGNORECASE)
_INLINE = re.compile(rf"(?P<h>{_HEADING_ALT})\s*:\s*(?=\S)", re.IGNORECASE)
# A heading glued to running text, for example "...tools. Requirements: SQL".
_MID_LINE = re.compile(
    rf"(?<=[.;!?)])\s+(?P<h>{_HEADING_ALT})\s*:\s*(?=\S)", re.IGNORECASE
)

_SENTENCE_BREAKS = ".\n;!?"

_BOILERPLATE = re.compile(
    r"cv matching|upload (?:your )?(?:cv|resume)|job alerts?|featured jobs|"
    r"recruit candidates|employer dashboard|never pay|no fees? (?:for|to)|"
    r"subscribe|share this job|equal opportunit|report this job|click here",
    re.IGNORECASE,
)

_PREFERRED = re.compile(
    r"\b(?:preferred|desirable|advantage|advantageous|nice to have|an asset|bonus)\b",
    re.IGNORECASE,
)

_CRITERION_RANK = {"required": 3, "duty": 2, "role": 2, "preferred": 1}


def _trim(text: str, start: int, end: int) -> Tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _sentence_bounds(text: str, index: int) -> Tuple[int, int]:
    left = index
    while left > 0 and text[left - 1] not in _SENTENCE_BREAKS:
        left -= 1
    right = index
    while right < len(text) and text[right] not in _SENTENCE_BREAKS:
        right += 1
    return left, min(right + 1, len(text))


def _mask_boilerplate(text: str) -> str:
    """Blank the sentences holding publisher boilerplate, keeping offsets."""
    masked = list(text)
    for match in _BOILERPLATE.finditer(text):
        left, right = _sentence_bounds(text, match.start())
        for index in range(left, right):
            if masked[index] != "\n":
                masked[index] = " "
    return "".join(masked)


def split_sections(text: str) -> List[Dict[str, Any]]:
    """Split a description into labelled sections with offsets into ``text``.

    Standalone headings ("Responsibilities", "Selection Criteria"), inline
    headings ("Requirements: CPA certification") and headings glued after a
    sentence end are recognised. Text before the first heading is
    ``unlabelled``.
    """
    boundaries: List[Tuple[int, int, str, str]] = []
    pos = 0
    for line in text.split("\n"):
        line_start = pos
        pos += len(line) + 1
        prefix = _LINE_PREFIX.match(line)
        body_start = prefix.end() if prefix else 0
        body = line[body_start:].rstrip()
        standalone = _STANDALONE.fullmatch(body)
        if standalone:
            heading = standalone.group("h")
            boundaries.append(
                (
                    line_start + body_start,
                    min(pos, len(text)),
                    _HEADING_KINDS[heading.lower()],
                    heading,
                )
            )
            continue
        about = COMPANY_ABOUT.match(body)
        if about:
            boundaries.append(
                (
                    line_start + body_start,
                    line_start + body_start + about.end(),
                    "company",
                    "about",
                )
            )
        inline = None if about else _INLINE.match(body)
        if inline:
            heading = inline.group("h")
            boundaries.append(
                (
                    line_start + body_start,
                    line_start + body_start + inline.end(),
                    _HEADING_KINDS[heading.lower()],
                    heading,
                )
            )
        first = about or inline
        search_from = body_start + first.end() if first else body_start
        for mid in _MID_LINE.finditer(line, search_from):
            heading = mid.group("h")
            boundaries.append(
                (
                    line_start + mid.start("h"),
                    line_start + mid.end(),
                    _HEADING_KINDS[heading.lower()],
                    heading,
                )
            )

    boundaries.sort(key=lambda item: item[0])
    sections: List[Dict[str, Any]] = []
    first_start = boundaries[0][0] if boundaries else len(text)
    lead_start, lead_end = _trim(text, 0, first_start)
    if lead_end > lead_start:
        sections.append(
            {
                "kind": "unlabelled",
                "heading": None,
                "start": lead_start,
                "end": lead_end,
            }
        )
    for index, (head_start, content_start, kind, heading) in enumerate(boundaries):
        next_start = (
            boundaries[index + 1][0] if index + 1 < len(boundaries) else len(text)
        )
        start, end = _trim(text, content_start, next_start)
        if end > start:
            sections.append(
                {"kind": kind, "heading": heading, "start": start, "end": end}
            )
    return sections


def _sentence_spans(masked: str) -> List[Tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"[^\n;.]+", masked)]


def _criterion(kind: str, sentence: str | None) -> str:
    if kind == "duties":
        return "duty"
    if kind in {"overview", "role"}:
        return "role"
    if kind == "preferred":
        return "preferred"
    if kind == "requirements" and sentence and _PREFERRED.search(sentence):
        return "preferred"
    return "required"


def _alternatives(name: str, text: str) -> List[str]:
    terms = SKILL_PATTERNS.get(name, [])
    found: List[str] = []
    for term in terms:
        clean = term.strip()
        if not clean:
            continue
        if re.search(rf"(?<!\w){re.escape(clean)}(?!\w)", text, re.IGNORECASE):
            if clean not in found:
                found.append(clean)
    return found


def _kind_at(sections: List[Dict[str, Any]], offset: int | None) -> str | None:
    if offset is None:
        return None
    for section in sections:
        if section["start"] <= offset < section["end"]:
            return section["kind"]
    return None


def _merge(merged: Dict[str, Dict[str, Any]], name: str, entry: Dict[str, Any]) -> None:
    current = merged.get(name)
    if current is None:
        merged[name] = entry
        return
    if entry["confidence"] > current["confidence"]:
        best = entry
        other = current
    else:
        best = current
        other = entry
    if _CRITERION_RANK[other["criterion"]] > _CRITERION_RANK[best["criterion"]]:
        best = {**best, "criterion": other["criterion"]}
    best["alternatives"] = sorted(
        set(best["alternatives"]) | set(other["alternatives"]),
        key=lambda term: (
            SKILL_PATTERNS.get(name, []).index(term)
            if term in SKILL_PATTERNS.get(name, [])
            else 0
        ),
    )
    merged[name] = best


def extract_role_skills(text: str | None) -> Dict[str, Any]:
    """Extract skills from duties and requirements only.

    Returns ``skills`` (name to value, confidence, evidence, offsets, section,
    criterion and alternatives), ``excluded`` (skills the whole page would tag
    but the role text does not), and ``mode``: ``role_sections`` when headings
    identify duties or requirements, ``unlabelled_fallback`` when the advert is
    prose only, or ``none`` for empty input.
    """
    if not text or not text.strip():
        return {"skills": {}, "excluded": [], "mode": "none"}

    masked = _mask_boilerplate(text)
    sections = split_sections(text)
    has_role = any(section["kind"] in ROLE_KINDS for section in sections)
    if has_role:
        included_kinds = ROLE_KINDS
        mode = "role_sections"
    else:
        included_kinds = frozenset({"unlabelled"})
        mode = "unlabelled_fallback"

    merged: Dict[str, Dict[str, Any]] = {}
    for section in sections:
        if section["kind"] not in included_kinds:
            continue
        start, end = section["start"], section["end"]
        segment = masked[start:end]
        sentences = [(start + s, start + e) for s, e in _sentence_spans(segment)]
        for name, info in extract_skills_detailed(segment).items():
            abs_start = None if info["start"] is None else start + info["start"]
            abs_end = None if info["end"] is None else start + info["end"]
            sentence = None
            if abs_start is not None:
                for s, e in sentences:
                    if s <= abs_start < e:
                        sentence = masked[s:e]
                        break
            _merge(
                merged,
                name,
                {
                    "value": name,
                    "confidence": info["confidence"],
                    "evidence": info["evidence"],
                    "start": abs_start,
                    "end": abs_end,
                    "source": info["source"],
                    "section": section["kind"],
                    "criterion": _criterion(section["kind"], sentence),
                    "alternatives": _alternatives(name, segment),
                },
            )

    excluded: List[Dict[str, Any]] = []
    for name, info in extract_skills_detailed(text).items():
        if name in merged:
            continue
        kind = _kind_at(sections, info["start"])
        reason = (
            "publisher_or_company_copy"
            if kind in {"company", "site"}
            else "outside_role_sections"
        )
        excluded.append(
            {
                "value": name,
                "evidence": info["evidence"],
                "section": kind,
                "reason": reason,
            }
        )

    return {"skills": merged, "excluded": excluded, "mode": mode}
