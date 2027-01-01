"""Deterministic extraction quality audit for stored vacancies (EXTRACT-05).

The audit is read-only. It compares each stored job post with its own source
text and reports findings that name the field, the evidence span and a
recommended fix. It never writes to the database and never repairs data.

Checks:
1. Requirements section present in source text but empty in requirements_raw.
2. Collapsed descriptions and lost bullet lists.
3. Publisher boilerplate and CV promotions retained in description_clean.
4. Stored skills without support in duties or requirements, including skills
   that only company or site copy would produce.
5. Missing employer, location, tenure and publication date.
6. Missing or doubtful application destinations.
7. Preferred criteria stored as required.
8. Conflicting experience figures.
9. Entity evidence that does not contain its value.
10. Per-source reports with the reason and recommendation for each failure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..db.models import JobEntities, JobPost, JobSkill, Skill
from ..normalization.role_skills import extract_role_skills, split_sections

REQUIREMENT_KINDS = frozenset({"requirements", "preferred", "role"})
CHUNK_SIZE = 500

_BOILERPLATE_TERMS = (
    "cv matching",
    "resume matching",
    "upload your cv",
    "upload resume",
    "create job alert",
    "job alert",
    "featured jobs",
    "recommended jobs",
    "similar jobs",
    "top employers",
    "career advice",
    "interview tips",
    "salary guide",
    "subscribe to our newsletter",
    "follow us on",
    "download our app",
    "terms and conditions",
    "privacy policy",
    "cookie policy",
    "advertise with us",
    "post a job",
    "employers login",
    "job seekers login",
)

_CV_PROMOTION_TERMS = (
    "professional cv writing",
    "cv writing service",
    "resume writing service",
    "get your cv reviewed",
    "free cv review",
    "cv template",
    "resume template",
    "cover letter template",
    "buy cv",
    "purchase resume",
)

_PREFERRED_RE = re.compile(
    r"\b(?:preferred|desirable|advantage|advantageous|nice to have|an asset|"
    r"bonus|ideally)\b",
    re.IGNORECASE,
)
_CRITERIA_MARKERS = frozenset(
    {
        "preferred",
        "desirable",
        "advantage",
        "advantageous",
        "nice",
        "have",
        "asset",
        "bonus",
        "ideally",
        "added",
    }
)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "be",
        "would",
        "will",
        "to",
        "and",
        "or",
        "of",
        "in",
        "with",
        "at",
        "for",
        "on",
    }
)
_URL_STOPWORDS = frozenset(
    {
        "apply",
        "now",
        "job",
        "jobs",
        "vacancy",
        "vacancies",
        "view",
        "listing",
        "careers",
        "career",
        "kenya",
        "www",
        "html",
        "the",
        "and",
        "for",
        "with",
    }
)
_EXPERIENCE_RE = re.compile(
    r"(\d+)\s*(?:\+|plus)?\s*years?\s*(?:of)?\s*experience", re.IGNORECASE
)
_PUBLISHER_DATE_RE = re.compile(
    r"\b(?:published|posted|date posted|closing date|deadline)\b", re.IGNORECASE
)
_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s")


def _phrase(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)


_BOILERPLATE_PATTERNS = tuple((term, _phrase(term)) for term in _BOILERPLATE_TERMS)
_CV_PROMOTION_PATTERNS = tuple((term, _phrase(term)) for term in _CV_PROMOTION_TERMS)


@dataclass
class QualityFinding:
    """A single extraction quality finding."""

    check: str
    severity: str  # "error", "warning", "info"
    message: str
    evidence: str = ""
    confidence: float = 0.0
    field: Optional[str] = None
    span_start: Optional[int] = None
    span_end: Optional[int] = None
    recommendation: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check": self.check,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence,
            "confidence": round(self.confidence, 2),
            "field": self.field,
            "span_start": self.span_start,
            "span_end": self.span_end,
            "recommendation": self.recommendation,
        }


@dataclass
class QualityResult:
    """Quality validation outcome for one job post."""

    job_id: int
    source: str
    title: Optional[str]
    passed: bool
    score: float  # 0..1, higher is cleaner
    findings: List[QualityFinding] = field(default_factory=list)
    criteria: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "source": self.source,
            "title": self.title,
            "passed": self.passed,
            "score": round(self.score, 4),
            "criteria": dict(self.criteria),
            "findings": [f.to_dict() for f in self.findings],
        }


def _window(text: str, start: int, end: int) -> str:
    return text[max(0, start - 20) : end + 40]


def _sentence_spans(text: str) -> Iterator[Tuple[int, int, str]]:
    for match in re.finditer(r"[^\n;.]+", text):
        sentence = match.group(0).strip()
        if sentence:
            yield match.start(), match.end(), sentence


def _content_tokens(text: str) -> frozenset[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return frozenset(
        word
        for word in words
        if word not in _STOPWORDS and word not in _CRITERIA_MARKERS
    )


def _requirement_sections(source: str) -> List[Dict[str, Any]]:
    return [s for s in split_sections(source) if s["kind"] in REQUIREMENT_KINDS]


def _url_tokens(text: str) -> frozenset[str]:
    words = re.findall(r"[a-z]{3,}", text.lower())
    return frozenset(w for w in words if w not in _URL_STOPWORDS)


def _host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def check_missing_requirements(
    raw: Optional[str],
    clean: Optional[str],
    requirements_raw: Optional[str],
    title: Optional[str],
) -> List[QualityFinding]:
    """Check 1: a requirements section exists in source text but is not stored."""
    source = raw or clean or ""
    if not source.strip() or (requirements_raw or "").strip():
        return []
    sections = _requirement_sections(source)
    if not sections:
        return []
    section = sections[0]
    heading = section["heading"] or "requirements"
    return [
        QualityFinding(
            check="missing_requirements",
            severity="error",
            message=(
                f"Source has a '{heading}' section but requirements_raw is empty."
            ),
            evidence=source[section["start"] : section["end"]][:160],
            confidence=0.9,
            field="requirements_raw",
            span_start=section["start"],
            span_end=section["end"],
            recommendation=(
                "Populate requirements_raw from the source section and keep its "
                "bullets and required or preferred wording."
            ),
        )
    ]


def check_collapsed_description(
    raw: Optional[str], clean: Optional[str]
) -> List[QualityFinding]:
    """Check 2: collapsed descriptions and lost bullet lists."""
    findings: List[QualityFinding] = []
    if not raw:
        return findings
    if not clean:
        findings.append(
            QualityFinding(
                check="description_clean_missing",
                severity="warning",
                message="Source has text but description_clean is empty.",
                evidence=raw[:120],
                confidence=0.8,
                field="description_clean",
                recommendation="Run clean_description() on the source text.",
            )
        )
        return findings

    raw_lines = [line for line in raw.splitlines() if line.strip()]
    clean_lines = [line for line in clean.splitlines() if line.strip()]
    raw_bullets = sum(1 for line in raw_lines if _BULLET_RE.match(line))
    clean_bullets = sum(1 for line in clean_lines if _BULLET_RE.match(line))

    if raw_bullets and not clean_bullets:
        findings.append(
            QualityFinding(
                check="lost_bullet_lists",
                severity="warning",
                message=(
                    f"Source has {raw_bullets} bullet lines but description_clean "
                    "has none; list structure was lost."
                ),
                evidence=f"{raw_bullets} source bullets -> 0 clean bullets",
                confidence=0.8,
                field="description_clean",
                recommendation=(
                    "Keep list markers and line boundaries in description_clean."
                ),
            )
        )

    if len(raw_lines) > 5 and len(clean_lines) == 1:
        findings.append(
            QualityFinding(
                check="collapsed_description",
                severity="warning",
                message=(
                    f"Source has {len(raw_lines)} lines but description_clean is a "
                    "single line; line structure was lost."
                ),
                evidence=f"{len(raw_lines)} raw lines -> 1 clean line",
                confidence=0.75,
                field="description_clean",
                recommendation=(
                    "Use clean_description() rather than whitespace collapsing so "
                    "labelled lines and bullets survive."
                ),
            )
        )
    return findings


def check_boilerplate_and_promotions(clean: Optional[str]) -> List[QualityFinding]:
    """Check 3: publisher boilerplate, advertisements and CV promotions."""
    findings: List[QualityFinding] = []
    if not clean:
        return findings
    for term, pattern in _BOILERPLATE_PATTERNS:
        match = pattern.search(clean)
        if match:
            findings.append(
                QualityFinding(
                    check="publisher_boilerplate",
                    severity="warning",
                    message=f"Publisher boilerplate retained in description: '{term}'.",
                    evidence=_window(clean, match.start(), match.end()),
                    confidence=0.7,
                    field="description_clean",
                    span_start=match.start(),
                    span_end=match.end(),
                    recommendation=(
                        "Strip publisher chrome such as alerts, promotions and "
                        "footer links from description_clean."
                    ),
                )
            )
    for term, pattern in _CV_PROMOTION_PATTERNS:
        match = pattern.search(clean)
        if match:
            findings.append(
                QualityFinding(
                    check="cv_promotion",
                    severity="error",
                    message=f"CV promotion retained in description: '{term}'.",
                    evidence=_window(clean, match.start(), match.end()),
                    confidence=0.85,
                    field="description_clean",
                    span_start=match.start(),
                    span_end=match.end(),
                    recommendation=(
                        "Remove CV-writing and resume-promotion copy; it is not "
                        "job content."
                    ),
                )
            )
    return findings


def check_unsupported_skills(
    raw: Optional[str],
    clean: Optional[str],
    skills: Optional[List[Dict[str, Any]]],
) -> List[QualityFinding]:
    """Check 4: stored skills without support in duties or requirements."""
    names = sorted(
        {
            str(item.get("name", "")).strip().lower()
            for item in skills or []
            if str(item.get("name", "")).strip()
        }
    )
    source = raw or clean or ""
    if not names or not source.strip():
        return []

    role = extract_role_skills(source)
    supported = set(role["skills"])
    copy_only = {
        item["value"]: item
        for item in role["excluded"]
        if item["reason"] == "publisher_or_company_copy"
    }
    findings: List[QualityFinding] = []
    for name in names:
        if name in supported:
            continue
        if name in copy_only:
            evidence = copy_only[name]["evidence"]
            findings.append(
                QualityFinding(
                    check="publisher_copy_skill",
                    severity="error",
                    message=(
                        f"Skill '{name}' is supported only by company or site copy, "
                        "not by duties or requirements."
                    ),
                    evidence=evidence,
                    confidence=0.85,
                    field="skills",
                    recommendation=(
                        f"Remove skill '{name}' or re-extract it from role sections."
                    ),
                )
            )
        else:
            findings.append(
                QualityFinding(
                    check="unsupported_skill",
                    severity="warning",
                    message=(
                        f"Skill '{name}' is stored but not found in duties or "
                        "requirements."
                    ),
                    evidence=name,
                    confidence=0.7,
                    field="skills",
                    recommendation=(
                        f"Verify skill '{name}' against the source before serving it."
                    ),
                )
            )
    return findings


def check_missing_core_fields(
    job: JobPost, entities: Optional[Dict[str, Any]]
) -> List[QualityFinding]:
    """Check 5: missing employer, location, tenure and publication date."""
    findings: List[QualityFinding] = []
    title = job.title_raw or ""
    entities = entities or {}

    org_name = job.organization.name if job.organization else None
    employer = (entities.get("employer") or {}).get("value")
    if not org_name and not employer:
        findings.append(
            QualityFinding(
                check="missing_employer",
                severity="error",
                message="No employer linked or extracted for this job post.",
                evidence=title,
                confidence=0.9,
                field="org_id",
                recommendation=(
                    "Link an Organization from the source, or leave the employer "
                    "blank rather than guessing."
                ),
            )
        )
    elif not org_name:
        findings.append(
            QualityFinding(
                check="employer_not_linked",
                severity="warning",
                message=f"Employer '{employer}' extracted but not linked.",
                evidence=str(employer),
                confidence=0.7,
                field="org_id",
                recommendation="Create or link an Organization for the employer.",
            )
        )

    if not job.location_id:
        location = (entities.get("location") or {}).get("value")
        if location:
            findings.append(
                QualityFinding(
                    check="location_not_linked",
                    severity="warning",
                    message=f"Location '{location}' extracted but not linked.",
                    evidence=str(location),
                    confidence=0.7,
                    field="location_id",
                    recommendation="Link the extracted location to a Location row.",
                )
            )
        else:
            findings.append(
                QualityFinding(
                    check="missing_location",
                    severity="error",
                    message="No location linked or extracted for this job post.",
                    evidence=title,
                    confidence=0.9,
                    field="location_id",
                    recommendation=(
                        "Extract the location from the source or leave it blank."
                    ),
                )
            )

    if not job.tenure:
        findings.append(
            QualityFinding(
                check="missing_tenure",
                severity="warning",
                message="Tenure (full-time, part-time or contract) is not recorded.",
                evidence=title,
                confidence=0.75,
                field="tenure",
                recommendation="Extract the employment type into the tenure field.",
            )
        )

    if not _PUBLISHER_DATE_RE.search(job.description_raw or ""):
        findings.append(
            QualityFinding(
                check="missing_publication_date",
                severity="info",
                message="No publisher date evidence found in source text.",
                evidence=title,
                confidence=0.6,
                field="description_raw",
                recommendation="Capture the publisher's posted or closing date.",
            )
        )
    return findings


def check_application_destination(job: JobPost) -> List[QualityFinding]:
    """Check 6: missing, listing-only or doubtful application destinations."""
    title = job.title_raw or ""
    application = (job.application_url or "").strip()
    listing = (job.source_url or "").strip()

    if not application:
        if listing:
            return [
                QualityFinding(
                    check="listing_fallback_only",
                    severity="warning",
                    message=(
                        "No application_url stored; only the source listing page "
                        "is available."
                    ),
                    evidence=listing,
                    confidence=0.7,
                    field="application_url",
                    recommendation=(
                        "Scan the detail page for the employer's apply link."
                    ),
                )
            ]
        return [
            QualityFinding(
                check="missing_application_destination",
                severity="error",
                message="No application_url or source_url stored for this post.",
                evidence=title,
                confidence=0.9,
                field="application_url",
                recommendation="Capture an application destination.",
            )
        ]

    if listing and _host(application) == _host(listing):
        app_path = urlparse(application).path.rstrip("/")
        listing_path = urlparse(listing).path.rstrip("/")
        if app_path == listing_path:
            return [
                QualityFinding(
                    check="listing_fallback_only",
                    severity="warning",
                    message="application_url repeats the source listing page.",
                    evidence=application,
                    confidence=0.7,
                    field="application_url",
                    recommendation=(
                        "Replace the listing page with the employer's apply link."
                    ),
                )
            ]
        if not (_url_tokens(title) & _url_tokens(app_path)):
            return [
                QualityFinding(
                    check="application_destination_mismatch",
                    severity="warning",
                    message=(
                        "Publisher-hosted application link shares no words with the "
                        "vacancy title; it may point at another vacancy."
                    ),
                    evidence=application,
                    confidence=0.5,
                    field="application_url",
                    recommendation=(
                        "Verify that the apply link belongs to this vacancy before "
                        "offering Apply."
                    ),
                )
            ]
    if listing and _host(application) != _host(listing):
        return [
            QualityFinding(
                check="application_destination_unverified",
                severity="info",
                message="Application link is on another host and was not followed.",
                evidence=application,
                confidence=0.5,
                field="application_url",
                recommendation=(
                    "Follow the link in a live check before treating it as verified."
                ),
            )
        ]
    return []


def check_required_vs_preferred(
    raw: Optional[str], requirements_raw: Optional[str]
) -> List[QualityFinding]:
    """Check 7: preferred criteria stored without their preferred wording."""
    stored = (requirements_raw or "").strip()
    source = raw or ""
    if not stored or not source.strip():
        return []

    stored_lines = [line for line in re.split(r"[\n;]", stored) if line.strip()]
    findings: List[QualityFinding] = []
    for section in _requirement_sections(source):
        text = source[section["start"] : section["end"]]
        for start, end, sentence in _sentence_spans(text):
            if not _PREFERRED_RE.search(sentence):
                continue
            wanted = _content_tokens(sentence)
            if len(wanted) < 2:
                continue
            for line in stored_lines:
                if _PREFERRED_RE.search(line):
                    continue
                have = _content_tokens(line)
                if not have:
                    continue
                overlap = len(wanted & have) / len(wanted | have)
                if overlap >= 0.8:
                    findings.append(
                        QualityFinding(
                            check="preferred_stored_as_required",
                            severity="warning",
                            message=(
                                "A preferred criterion is stored without its "
                                "preferred wording and may read as a minimum."
                            ),
                            evidence=sentence,
                            confidence=0.7,
                            field="requirements_raw",
                            span_start=section["start"] + start,
                            span_end=section["start"] + end,
                            recommendation=(
                                "Keep the 'preferred' wording on this criterion."
                            ),
                        )
                    )
                    break
    return findings


def criteria_summary(source: Optional[str]) -> Dict[str, int]:
    """Count required and preferred criteria sentences in requirement sections."""
    counts = {"required": 0, "preferred": 0}
    text = source or ""
    for section in _requirement_sections(text):
        for _, _, sentence in _sentence_spans(text[section["start"] : section["end"]]):
            key = (
                "preferred"
                if section["kind"] == "preferred" or _PREFERRED_RE.search(sentence)
                else "required"
            )
            counts[key] += 1
    return counts


def check_inconsistent_experience(
    raw: Optional[str], clean: Optional[str]
) -> List[QualityFinding]:
    """Check 8: conflicting experience figures in the role text."""
    source = raw or clean or ""
    sections = _requirement_sections(source)
    text = (
        "\n".join(source[s["start"] : s["end"]] for s in sections)
        if sections
        else source
    )
    if not text:
        return []

    matches = list(_EXPERIENCE_RE.finditer(text))
    if len(matches) < 2:
        return []
    values = [int(m.group(1)) for m in matches]
    if max(values) - min(values) <= 3:
        return []
    start, end = matches[0].start(), matches[-1].end()
    return [
        QualityFinding(
            check="inconsistent_experience",
            severity="warning",
            message=(
                "Conflicting experience requirements: "
                f"{' and '.join(str(v) for v in values)} years."
            ),
            evidence=_window(text, start, end),
            confidence=0.7,
            field="experience",
            span_start=start,
            span_end=end,
            recommendation=(
                "Keep the employer's stated minimum as the authoritative value."
            ),
        )
    ]


def check_unsupported_evidence_spans(
    entities: Optional[Dict[str, Any]],
) -> List[QualityFinding]:
    """Check 9: entities whose evidence is missing or does not contain the value."""
    findings: List[QualityFinding] = []
    for key, item in (entities or {}).items():
        if not isinstance(item, dict):
            continue
        value = str(item.get("value") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        if not value:
            continue
        if not evidence:
            findings.append(
                QualityFinding(
                    check="missing_entity_evidence",
                    severity="error",
                    message=f"Entity '{key}' has a value but no evidence span.",
                    evidence=value,
                    confidence=0.9,
                    field=key,
                    recommendation="Drop the entity or re-extract it with evidence.",
                )
            )
        elif value.lower() not in evidence.lower():
            findings.append(
                QualityFinding(
                    check="unsupported_entity_evidence",
                    severity="warning",
                    message=(
                        f"Evidence for '{key}' does not contain its value '{value}'."
                    ),
                    evidence=evidence,
                    confidence=0.8,
                    field=key,
                    recommendation=(
                        "Re-extract the entity with evidence that contains the value."
                    ),
                )
            )
    return findings


def validate_job(
    job: JobPost,
    entities: Optional[Dict[str, Any]] = None,
    skills: Optional[List[Dict[str, Any]]] = None,
) -> QualityResult:
    """Run every quality check against one job post."""
    title = job.title_raw or ""
    raw = job.description_raw or None
    clean = job.description_clean or None
    requirements_raw = job.requirements_raw or None

    findings: List[QualityFinding] = []
    findings += check_missing_requirements(raw, clean, requirements_raw, title)
    findings += check_collapsed_description(raw, clean)
    findings += check_boilerplate_and_promotions(clean)
    findings += check_unsupported_skills(raw, clean, skills)
    findings += check_missing_core_fields(job, entities)
    findings += check_application_destination(job)
    findings += check_required_vs_preferred(raw, requirements_raw)
    findings += check_inconsistent_experience(raw, clean)
    findings += check_unsupported_evidence_spans(entities)

    penalty = {"error": 0.25, "warning": 0.1, "info": 0.05}
    score = 1.0 - sum(penalty.get(f.severity, 0.1) for f in findings)
    score = max(0.0, min(1.0, round(score, 4)))
    passed = not any(f.severity == "error" for f in findings)

    return QualityResult(
        job_id=job.id,
        source=job.source,
        title=title,
        passed=passed,
        score=score,
        findings=findings,
        criteria=criteria_summary(raw or clean),
    )


def validate_jobs(
    jobs: Iterable[JobPost],
    entities_by_job: Optional[Dict[int, Dict[str, Any]]] = None,
    skills_by_job: Optional[Dict[int, List[Dict[str, Any]]]] = None,
) -> List[QualityResult]:
    """Run quality validation across many job posts."""
    entities_by_job = entities_by_job or {}
    skills_by_job = skills_by_job or {}
    return [
        validate_job(
            job,
            entities=entities_by_job.get(job.id),
            skills=skills_by_job.get(job.id),
        )
        for job in jobs
    ]


def per_source_report(results: List[QualityResult]) -> Dict[str, Any]:
    """Aggregate pass rates, scores and failure reasons per source."""
    by_source: Dict[str, Dict[str, Any]] = {}
    for result in results:
        entry = by_source.setdefault(
            result.source,
            {"total": 0, "passed": 0, "score_sum": 0.0, "checks": {}},
        )
        entry["total"] += 1
        entry["passed"] += 1 if result.passed else 0
        entry["score_sum"] += result.score
        for finding in result.findings:
            check = entry["checks"].setdefault(
                finding.check,
                {
                    "count": 0,
                    "severities": {},
                    "recommendation": finding.recommendation,
                },
            )
            check["count"] += 1
            check["severities"][finding.severity] = (
                check["severities"].get(finding.severity, 0) + 1
            )

    sources = []
    for source, entry in sorted(
        by_source.items(), key=lambda kv: (-kv[1]["total"], kv[0])
    ):
        total = entry["total"]
        checks = dict(
            sorted(entry["checks"].items(), key=lambda kv: (-kv[1]["count"], kv[0]))
        )
        sources.append(
            {
                "source": source,
                "total": total,
                "passed": entry["passed"],
                "failed": total - entry["passed"],
                "pass_rate": round(entry["passed"] / total, 4),
                "average_score": round(entry["score_sum"] / total, 4),
                "checks": checks,
            }
        )
    return {
        "total_jobs": len(results),
        "passed_jobs": sum(1 for r in results if r.passed),
        "failed_jobs": sum(1 for r in results if not r.passed),
        "average_score": round(sum(r.score for r in results) / len(results), 4)
        if results
        else 0.0,
        "by_source": sources,
    }


def _chunks(values: List[int]) -> Iterator[List[int]]:
    for start in range(0, len(values), CHUNK_SIZE):
        yield values[start : start + CHUNK_SIZE]


def load_audit_rows(
    db: Session, source: Optional[str] = None, limit: Optional[int] = None
) -> Tuple[List[JobPost], Dict[int, Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
    """Read active, processed posts with their entities and skill names."""
    stmt = (
        select(JobPost)
        .options(joinedload(JobPost.organization))
        .where(
            JobPost.is_active.is_(True),
            JobPost.processed_at.is_not(None),
            func.length(func.trim(JobPost.description_raw)) > 0,
        )
        .order_by(JobPost.id)
    )
    if source:
        stmt = stmt.where(JobPost.source == source)
    if limit:
        stmt = stmt.limit(limit)
    jobs = list(db.execute(stmt).scalars().unique())

    ids = [job.id for job in jobs]
    entities: Dict[int, Dict[str, Any]] = {}
    skills: Dict[int, List[Dict[str, Any]]] = {}
    for chunk in _chunks(ids):
        rows = db.execute(
            select(JobEntities.job_id, JobEntities.entities).where(
                JobEntities.job_id.in_(chunk)
            )
        )
        for job_id, value in rows:
            entities[job_id] = value or {}
        rows = db.execute(
            select(JobSkill.job_post_id, Skill.name)
            .join(Skill, Skill.id == JobSkill.skill_id)
            .where(JobSkill.job_post_id.in_(chunk))
            .order_by(JobSkill.job_post_id, Skill.name)
        )
        for job_id, name in rows:
            skills.setdefault(job_id, []).append({"name": name})
    return jobs, entities, skills


def audit_database(
    db: Session,
    source: Optional[str] = None,
    limit: Optional[int] = 500,
    include_jobs: bool = False,
) -> Dict[str, Any]:
    """Read-only audit report. Performs SELECT statements only."""
    jobs, entities, skills = load_audit_rows(db, source=source, limit=limit)
    results = validate_jobs(jobs, entities_by_job=entities, skills_by_job=skills)
    report: Dict[str, Any] = {
        "read_only": True,
        "filter": {"source": source, "limit": limit},
        "rows_in": len(jobs),
        "rows_validated": len(results),
        "summary": per_source_report(results),
    }
    if include_jobs:
        report["jobs"] = [result.to_dict() for result in results]
    return report
