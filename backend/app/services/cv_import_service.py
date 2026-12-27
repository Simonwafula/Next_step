"""CV upload text extraction and profile/evidence import (TODO-F01).

The upload is processed in memory and never written to disk or a public
folder. Extraction is deterministic: return a reviewable preview first, then
apply only the fields and evidence items the user confirms.
"""

from __future__ import annotations

import re
from functools import lru_cache
from io import BytesIO
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import CandidateEvidence, User, UserProfile, VerificationProvenance
from ..normalization.locations import extract_place_mention
from ..normalization.skill_mapping import canonicalize_skill, load_skill_mapping

CV_IMPORT_VERSION = "cv-upload-v1"
MAX_CV_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 50_000
MAX_PDF_PAGES = 15
MAX_DOCX_XML_BYTES = 3 * 1024 * 1024
MAX_EVIDENCE_ITEMS = 25
MAX_EVIDENCE_APPLY = 50
MAX_SKILLS = 60
ALLOWED_CV_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_EVIDENCE_TYPES = frozenset(
    {
        "portfolio_item",
        "project",
        "work_sample",
        "gig",
        "informal_work",
        "certification",
    }
)
ALLOWED_EXPERIENCE_LEVELS = frozenset(
    {"entry", "junior", "mid", "senior", "lead", "executive", "director"}
)


class CvImportError(Exception):
    """Expected, user-safe CV import failure."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# ---------------------------------------------------------------------------
# File validation and text extraction
# ---------------------------------------------------------------------------


def _file_extension(filename: str) -> str:
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if "." not in name:
        return ""
    return "." + name.rsplit(".", 1)[-1].lower()


def safe_upload_filename(filename: str) -> str:
    name = (filename or "cv").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f]", "", name).strip()
    return (name or "cv")[:120]


def _extract_pdf_text(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise CvImportError(415, "The uploaded file is not a valid PDF.")
    try:
        from pypdf import PdfReader
    except Exception:
        raise CvImportError(503, "PDF reading is not available right now.")
    try:
        reader = PdfReader(BytesIO(content))
        if getattr(reader, "is_encrypted", False):
            try:
                decrypted = reader.decrypt("")
            except Exception:
                decrypted = 0
            if not decrypted:
                raise CvImportError(
                    422,
                    "Password-protected PDFs are not supported. "
                    "Remove the password and try again.",
                )
        parts: list[str] = []
        total = 0
        for page in reader.pages[:MAX_PDF_PAGES]:
            page_text = page.extract_text() or ""
            if page_text:
                parts.append(page_text)
                total += len(page_text)
            if total >= MAX_TEXT_CHARS:
                break
        return "\n".join(parts)
    except CvImportError:
        raise
    except Exception:
        raise CvImportError(
            415,
            "We could not read that PDF file. "
            "Try a different PDF or upload a TXT/DOCX copy.",
        )


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _extract_docx_text(content: bytes) -> str:
    try:
        with ZipFile(BytesIO(content)) as archive:
            try:
                info = archive.getinfo("word/document.xml")
            except KeyError:
                raise CvImportError(415, "The uploaded file is not a valid DOCX.")
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise CvImportError(
                    413, "The uploaded DOCX file is too large to process."
                )
            with archive.open(info) as handle:
                xml_bytes = handle.read(MAX_DOCX_XML_BYTES + 1)
            if len(xml_bytes) > MAX_DOCX_XML_BYTES:
                raise CvImportError(
                    413, "The uploaded DOCX file is too large to process."
                )
            upper_xml = xml_bytes.upper()
            if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
                raise CvImportError(415, "The uploaded DOCX contains unsupported XML.")
    except CvImportError:
        raise
    except (BadZipFile, OSError, RuntimeError, ValueError):
        raise CvImportError(415, "The uploaded file is not a valid DOCX.")
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        raise CvImportError(415, "The uploaded file is not a valid DOCX.")

    lines: list[str] = []
    for element in root.iter():
        if _local_name(element.tag) != "p":
            continue
        pieces: list[str] = []
        for child in element.iter():
            name = _local_name(child.tag)
            if name == "t" and child.text:
                pieces.append(child.text)
            elif name == "tab":
                pieces.append(" ")
            elif name in {"br", "cr"}:
                pieces.append("\n")
        line = "".join(pieces).strip()
        if line:
            lines.extend(part.strip() for part in line.split("\n") if part.strip())
    return "\n".join(lines)


def _decode_txt(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return content.decode("utf-16")
        except UnicodeDecodeError:
            pass
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("latin-1")


def _normalize_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\t", " ")
    text = "".join(ch for ch in text if ch == "\n" or ord(ch) >= 32 or ch in "\t")
    lines = [re.sub(r"[ ]+", " ", line).strip() for line in text.split("\n")]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    if len(normalized) > MAX_TEXT_CHARS:
        normalized = normalized[:MAX_TEXT_CHARS]
    return normalized.strip()


def extract_cv_text(filename: str, content: bytes) -> tuple[str, str]:
    """Validate an uploaded CV and return (normalized_text, file_type)."""
    ext = _file_extension(filename)
    if ext not in ALLOWED_CV_EXTENSIONS:
        raise CvImportError(
            415, "Unsupported file type. Upload a PDF, DOCX, or TXT file."
        )
    if not content:
        raise CvImportError(422, "The uploaded file is empty.")
    if len(content) > MAX_CV_BYTES:
        raise CvImportError(
            413,
            f"CV file is too large (maximum {MAX_CV_BYTES // (1024 * 1024)} MB).",
        )
    if ext == ".pdf":
        text, file_type = _extract_pdf_text(content), "pdf"
    elif ext == ".docx":
        text, file_type = _extract_docx_text(content), "docx"
    else:
        text, file_type = _decode_txt(content), "txt"

    text = _normalize_text(text)
    if not text:
        raise CvImportError(
            422,
            "No readable text was found in this file. Scanned PDFs are not "
            "supported; upload a text-based PDF, DOCX, or TXT file.",
        )
    return text, file_type


# ---------------------------------------------------------------------------
# Deterministic parsing helpers
# ---------------------------------------------------------------------------

_SECTION_HEADERS = (
    (
        "skills",
        r"(?:technical\s+|professional\s+|core\s+|key\s+|personal\s+)?"
        r"skills(?:\s*(?:&|and)\s*(?:tools|technologies))?|"
        r"competencies|core\s+competencies|technical\s+proficiencies|"
        r"areas\s+of\s+expertise",
    ),
    (
        "experience",
        r"(?:work|professional|employment|relevant|industry)?\s*"
        r"experience(?:\s+history)?|employment(?:\s+history)?|"
        r"work\s+history|career\s+history|internships?",
    ),
    (
        "education",
        r"education(?:\s+and\s+training)?|academic\s+background|"
        r"academic\s+qualifications|qualifications",
    ),
    (
        "projects",
        r"(?:personal\s+|selected\s+|key\s+|academic\s+)?projects",
    ),
    (
        "certifications",
        r"certifications?|certificates?|licenses?"
        r"(?:\s*(?:&|and)\s*certifications?)?",
    ),
    ("portfolio", r"portfolio|work\s+samples"),
    (
        "summary",
        r"(?:professional\s+)?summary|profile|career\s+objective|"
        r"objective|about\s+me",
    ),
    ("languages", r"languages"),
    ("references", r"references"),
    ("awards", r"awards|honors|honours"),
    ("interests", r"interests|hobbies"),
)

_INLINE_SECTION_PATTERNS = [
    (
        name,
        re.compile(rf"^(?:{pattern})\s*[:\-–]\s*(.+)$", re.IGNORECASE),
    )
    for name, pattern in _SECTION_HEADERS
]
_SECTION_HEADING_PATTERNS = [
    (name, re.compile(rf"^(?:{pattern})$", re.IGNORECASE))
    for name, pattern in _SECTION_HEADERS
]

_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_MONTH_RE = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
    r"nov(?:ember)?|dec(?:ember)?)"
)
_DATE_TOKEN = rf"(?:{_MONTH_RE}\.?\s+\d{{4}}|\d{{4}})"
_DATE_RANGE_RE = re.compile(
    rf"(?P<start>{_DATE_TOKEN})\s*(?:-|–|—|to)\s*"
    rf"(?P<end>{_DATE_TOKEN}|present|current|now)",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://[^\s<>\"'\])]+", re.IGNORECASE)
_LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/(?:in|pub)/[A-Za-z0-9_%./\-]+",
    re.IGNORECASE,
)
_BULLET_RE = re.compile(r"^[\s\-•*▪◦·●‣]+")
_DEGREE_RE = re.compile(
    r"\b(?:Bachelor(?:'s)?(?:\s+(?:of|in))?|Master(?:'s)?(?:\s+(?:of|in))?|"
    r"B\.?Sc\.?|B\.?A\.?|B\.?Com\.?|B\.?Ed\.?|B\.?Tech\.?|"
    r"M\.?Sc\.?|M\.?A\.?|M\.?Ed\.?|M\.?Tech\.?|MBA|Ph\.?D\.?|"
    r"Doctorate|HND|Diploma(?:\s+in)?|Certificate(?:\s+in)?)"
    r"(?![A-Za-z])(?:[\s,]+[A-Za-z&/.\-]+){0,8}",
    re.IGNORECASE,
)


def _truncate(value: str, limit: int) -> str:
    value = re.sub(r"\s+", " ", (value or "").strip())
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 1)].rstrip() + "…"


def _match_section_heading(line: str) -> str | None:
    candidate = line.strip()
    if not candidate or len(candidate) > 70:
        return None
    candidate = re.sub(r"^\d+[.)]\s*", "", candidate).strip()
    candidate = candidate.rstrip(":").strip()
    if not candidate:
        return None
    for name, pattern in _SECTION_HEADING_PATTERNS:
        if pattern.match(candidate):
            return name
    return None


def _match_inline_section(line: str) -> tuple[str, str] | None:
    if len(line) > 300:
        return None
    for name, pattern in _INLINE_SECTION_PATTERNS:
        match = pattern.match(line.strip())
        if match:
            value = match.group(1).strip()
            if value:
                return name, value
    return None


def _split_sections(text: str) -> tuple[dict[str, list[str]], list[str]]:
    sections: dict[str, list[str]] = {}
    all_lines: list[str] = []
    current: str | None = None
    for raw in text.split("\n"):
        line = raw.strip()
        all_lines.append(line)
        if not line:
            if current is not None:
                sections.setdefault(current, []).append("")
            continue
        inline = _match_inline_section(line)
        if inline:
            name, value = inline
            sections.setdefault(name, []).append(value)
            current = name
            continue
        heading = _match_section_heading(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections.setdefault(current, []).append(line)
    return sections, all_lines


def _find_labelled(
    lines: list[str],
    labels: list[str],
    *,
    limit: int | None = None,
) -> tuple[str, str] | None:
    pattern = re.compile(rf"^(?:{'|'.join(labels)})\s*[:\-–]\s*(.+)$", re.IGNORECASE)
    for line in lines[:limit] if limit is not None else lines:
        match = pattern.match(line.strip())
        if match:
            value = match.group(1).strip()
            if value:
                return value, line.strip()
    return None


def _looks_like_name(line: str) -> bool:
    candidate = line.strip()
    if not candidate or len(candidate) > 80:
        return False
    if not re.fullmatch(r"[A-Za-z][A-Za-z'’.\- ]{1,79}", candidate):
        return False
    words = candidate.split()
    if not 2 <= len(words) <= 5:
        return False
    lowered = candidate.lower()
    blocked = (
        "curriculum",
        "vitae",
        "resume",
        "profile",
        "contact",
        "details",
        "information",
        "particulars",
        "summary",
        "skills",
        "education",
        "experience",
        "references",
        "referee",
        "objective",
        "address",
        "email",
        "phone",
        "nationality",
        "declaration",
    )
    if any(term in lowered for term in blocked):
        return False
    if extract_place_mention(candidate):
        return False
    if all(len(word) == 1 for word in words):
        return False
    return True


def _format_name(value: str) -> str:
    candidate = re.sub(r"\s+", " ", value.strip())
    if candidate.isupper():
        candidate = " ".join(word.capitalize() for word in candidate.split())
    return _truncate(candidate, 120)


def _extract_full_name(all_lines: list[str]) -> tuple[str, float, str] | None:
    labelled = _find_labelled(all_lines, [r"full\s+name", r"name"], limit=12)
    if labelled:
        value, line = labelled
        if _looks_like_name(value):
            return _format_name(value), 0.75, _truncate(line, 160)
    for line in all_lines[:10]:
        candidate = line.strip()
        if not candidate:
            continue
        if _match_section_heading(candidate) or _match_inline_section(candidate):
            continue
        if _looks_like_name(candidate):
            return _format_name(candidate), 0.55, _truncate(candidate, 160)
    return None


@lru_cache(maxsize=1)
def _known_skill_pattern() -> re.Pattern[str] | None:
    mapping = load_skill_mapping()
    terms: set[str] = set()
    for values in (mapping.get("taxonomy") or {}).values():
        if isinstance(values, list):
            for value in values:
                if isinstance(value, str):
                    terms.add(value.strip().lower())
    for item in mapping.get("custom_skills") or []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            terms.add(item["name"].strip().lower())
    # Single-letter or ambiguous short terms create noisy matches in prose.
    terms = {
        term
        for term in terms
        if term
        and len(term) >= 2
        and term not in {"go", "hr"}
        and not term.startswith("-")
    }
    if not terms:
        return None
    parts = sorted((re.escape(term) for term in terms), key=len, reverse=True)
    return re.compile(
        r"(?<![A-Za-z0-9_])(?:" + "|".join(parts) + r")(?![A-Za-z0-9_])",
        re.IGNORECASE,
    )


def _detect_skills_in_text(text: str) -> list[str]:
    if not text:
        return []
    pattern = _known_skill_pattern()
    if pattern is None:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for match in pattern.finditer(text):
        canonical = canonicalize_skill(match.group(0))
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        found.append(canonical)
        if len(found) >= 12:
            break
    return found


def _valid_skill_name(name: str) -> bool:
    if not name or len(name) > 50:
        return False
    if not re.search(r"[a-zA-Z]", name):
        return False
    if re.search(r"\b(?:19|20)\d{2}\b|\byears?\b", name):
        return False
    if len(name.split()) > 6:
        return False
    if name in {"and", "or", "etc", "skills", "skill"}:
        return False
    if "@" in name or ":" in name:
        return False
    return True


def _clean_skill_token(token: str) -> str:
    token = _BULLET_RE.sub("", token).strip(" .,;:|/-")
    token = re.sub(r"\s*\([^)]*\)", "", token).strip()
    token = re.sub(r"\s+[-–—]\s+.*\d.*$", "", token).strip()
    token = re.sub(
        r"^(?:strong|excellent|good|proven|solid|advanced|expert|"
        r"proficient|skilled|experienced)\s+",
        "",
        token,
        flags=re.IGNORECASE,
    )
    token = re.sub(r"^knowledge\s+of\s+", "", token, flags=re.IGNORECASE)
    token = re.sub(r"^experience\s+(?:in|with)\s+", "", token, flags=re.I)
    token = re.sub(r"^familiarity\s+with\s+", "", token, flags=re.IGNORECASE)
    token = re.sub(r"^(?:in|of)\s+", "", token, flags=re.IGNORECASE)
    token = re.sub(r"\s+skills?$", "", token, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", token).strip()


_SKILL_SENTENCE_STOPWORDS = {
    "with",
    "using",
    "years",
    "year",
    "experience",
    "experienced",
    "knowledge",
    "proficient",
    "proficiency",
    "familiar",
    "familiarity",
    "strong",
    "excellent",
    "ability",
    "abilities",
    "working",
    "practical",
    "exposure",
    "understanding",
}


def _explicit_skill_candidates(token: str) -> list[str]:
    cleaned = _clean_skill_token(token)
    if not cleaned:
        return []
    candidates: list[str] = []
    for part in re.split(r"\s+and\s+", cleaned, flags=re.IGNORECASE):
        candidate = part.strip(" .,;:|/-()[]{}\"'")
        if not candidate:
            continue
        words = candidate.split()
        if len(words) > 5:
            continue
        if {word.lower().strip(".,;:()") for word in words} & _SKILL_SENTENCE_STOPWORDS:
            continue
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+#./&()'\- ]*", candidate):
            continue
        candidates.append(candidate)
    return candidates


def _add_skill(skills: dict[str, float], value: str, confidence: float) -> bool:
    canonical = canonicalize_skill(value)
    if not canonical or canonical in skills or not _valid_skill_name(canonical):
        return False
    if len(skills) >= MAX_SKILLS:
        return False
    skills[canonical] = confidence
    return True


def _extract_skills(
    sections: dict[str, list[str]], text: str
) -> tuple[dict[str, float], dict[str, Any]]:
    skills: dict[str, float] = {}
    evidence_line: str | None = None
    explicit = False
    pattern = _known_skill_pattern()
    for raw_line in sections.get("skills", []):
        line = raw_line.strip()
        if not line:
            continue
        cleaned_line = _BULLET_RE.sub("", line).strip()
        if ":" in cleaned_line:
            prefix, remainder = cleaned_line.split(":", 1)
            if len(prefix.split()) <= 3 and remainder.strip():
                cleaned_line = remainder.strip()
        if evidence_line is None:
            evidence_line = _truncate(line, 180)
        if pattern is not None:
            for match in pattern.finditer(cleaned_line):
                if _add_skill(skills, match.group(0), 0.85):
                    explicit = True
        for token in re.split(r"[,;|•·\t]", cleaned_line):
            if not token.strip():
                continue
            for candidate in _explicit_skill_candidates(token):
                if _add_skill(skills, candidate, 0.85):
                    explicit = True

    if not skills:
        if pattern is not None:
            for match in pattern.finditer(text):
                if _add_skill(skills, match.group(0), 0.6):
                    if evidence_line is None:
                        line_start = text.rfind("\n", 0, match.start()) + 1
                        line_end = text.find("\n", match.end())
                        snippet = text[
                            line_start : line_end if line_end != -1 else None
                        ]
                        evidence_line = _truncate(snippet, 180)
                if len(skills) >= MAX_SKILLS:
                    break
    meta: dict[str, Any] = {}
    if skills:
        meta = {
            "confidence": 0.85 if explicit else 0.6,
            "evidence": evidence_line or "",
            "count": len(skills),
        }
    return dict(list(skills.items())[:MAX_SKILLS]), meta


def _extract_education(
    sections: dict[str, list[str]], all_lines: list[str]
) -> tuple[str, float, str] | None:
    education_lines = [
        line.strip() for line in sections.get("education", []) if line.strip()
    ]
    if education_lines:
        joined = "; ".join(education_lines[:3])
        return (
            _truncate(joined, 300),
            0.8,
            _truncate(education_lines[0], 200),
        )
    for line in all_lines:
        if not line.strip():
            continue
        match = _DEGREE_RE.search(line)
        if not match:
            continue
        value = match.group(0).strip(" ,;:-")
        if len(value) >= 4:
            return _truncate(value, 200), 0.65, _truncate(line, 200)
    return None


def _extract_role(
    all_lines: list[str], evidence: list[dict[str, Any]]
) -> tuple[str, float, str] | None:
    labelled = _find_labelled(
        all_lines,
        [
            r"current\s+(?:role|title|position)",
            r"target\s+role",
            r"professional\s+title",
            r"headline",
            r"role",
        ],
        limit=20,
    )
    if labelled:
        value, line = labelled
        if len(value) <= 255:
            return _truncate(value, 255), 0.8, _truncate(line, 180)
    for item in evidence:
        if item.get("evidence_type") != "informal_work":
            continue
        title = item.get("title") or ""
        role = re.split(r"\s*(?:\||—|–|\s+at\s+)\s*", title)[0].strip()
        if role:
            return _truncate(role, 255), 0.55, _truncate(title, 180)
    return None


_EXPERIENCE_LEVEL_WORDS = {
    "entry": "entry",
    "entry level": "entry",
    "entry-level": "entry",
    "graduate": "entry",
    "intern": "entry",
    "internship": "entry",
    "junior": "entry",
    "mid": "mid",
    "mid level": "mid",
    "mid-level": "mid",
    "intermediate": "mid",
    "senior": "senior",
    "lead": "senior",
    "principal": "senior",
    "staff": "senior",
    "executive": "executive",
    "director": "executive",
    "head": "executive",
    "vp": "executive",
}
_YEARS_EXPERIENCE_RE = re.compile(
    r"(\d{1,2})\+?\s*(?:-\s*\d{1,2}\s*)?years?(?:\s+of)?\s+"
    r"(?:relevant\s+|professional\s+|work\s+)?experience",
    re.IGNORECASE,
)


def _extract_experience_level(
    all_lines: list[str],
) -> tuple[str, float, str] | None:
    labelled = _find_labelled(
        all_lines,
        [r"experience\s+level", r"seniority(?:\s+level)?", r"career\s+level"],
        limit=20,
    )
    if labelled:
        value, line = labelled
        mapped = _EXPERIENCE_LEVEL_WORDS.get(value.strip().lower())
        if mapped:
            return mapped, 0.8, _truncate(line, 180)
    for line in all_lines:
        match = _YEARS_EXPERIENCE_RE.search(line)
        if not match:
            continue
        years = int(match.group(1))
        if years <= 2:
            level = "entry"
        elif years <= 4:
            level = "mid"
        elif years <= 7:
            level = "senior"
        else:
            level = "executive"
        return level, 0.55, _truncate(line, 180)
    return None


def _locations_from_value(value: str) -> list[str]:
    locations: list[str] = []
    for part in re.split(r"[,;/|]", value):
        part = part.strip()
        if not part:
            continue
        place = extract_place_mention(part)
        if place is None:
            cleaned = re.sub(r"[^A-Za-z' \-]", "", part).strip()
            if (
                2 <= len(cleaned) <= 40
                and len(cleaned.split()) <= 4
                and cleaned.lower() not in {"kenya", "kenyan", "east africa"}
            ):
                place = cleaned.title()
        if place and place.lower() not in {loc.lower() for loc in locations}:
            locations.append(place)
    return locations


def _extract_locations(all_lines: list[str]) -> tuple[list[str], float, str] | None:
    preferred = _find_labelled(
        all_lines,
        [r"preferred\s+locations?", r"preferred\s+work\s+locations?"],
    )
    if preferred:
        value, line = preferred
        locations = _locations_from_value(value)
        if locations:
            return locations[:10], 0.8, _truncate(line, 180)
    header_label = _find_labelled(
        all_lines,
        [
            r"location",
            r"based\s+in",
            r"current\s+location",
            r"city",
            r"county",
        ],
        limit=12,
    )
    if header_label:
        value, line = header_label
        locations = _locations_from_value(value)
        if locations:
            return locations[:10], 0.6, _truncate(line, 180)
    for line in all_lines[:12]:
        match = re.match(r"^based\s+in\s+(.+)$", line.strip(), re.IGNORECASE)
        if not match:
            continue
        locations = _locations_from_value(match.group(1))
        if locations:
            return locations[:10], 0.6, _truncate(line, 180)
    return None


def _extract_career_goals(
    sections: dict[str, list[str]], all_lines: list[str]
) -> tuple[str, float, str] | None:
    labelled = _find_labelled(
        all_lines,
        [
            r"career\s+goals?",
            r"career\s+objective",
            r"objective",
            r"aspirations?",
        ],
        limit=30,
    )
    if labelled:
        value, line = labelled
        return _truncate(value, 500), 0.75, _truncate(line, 180)
    summary = [line.strip() for line in sections.get("summary", []) if line.strip()]
    if summary:
        text = " ".join(summary[:2])
        return _truncate(text, 300), 0.45, _truncate(summary[0], 180)
    return None


def safe_http_url(value: str | None, *, max_length: int = 500) -> str | None:
    if not value:
        return None
    candidate = value.strip()
    if not candidate or len(candidate) > max_length:
        return None
    if "\\" in candidate or any(ch.isspace() or ord(ch) < 32 for ch in candidate):
        return None
    try:
        parts = urlsplit(candidate)
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    return candidate


def _extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    for match in _URL_RE.finditer(text):
        raw = match.group(0).rstrip(".,;:!?)]}\"'")
        safe = safe_http_url(raw)
        if safe and safe not in urls:
            urls.append(safe)
    return urls


def _is_linkedin(url: str) -> bool:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    return host == "linkedin.com" or host.endswith(".linkedin.com")


def _extract_links(
    text: str, all_lines: list[str]
) -> tuple[dict[str, str], dict[str, Any]]:
    links: dict[str, str] = {}
    meta: dict[str, Any] = {}
    urls = _extract_urls(text)
    linkedin = next((url for url in urls if _is_linkedin(url)), None)
    if linkedin is None:
        match = _LINKEDIN_RE.search(text)
        if match:
            raw = match.group(0)
            if not raw.lower().startswith(("http://", "https://")):
                raw = "https://" + raw
            linkedin = safe_http_url(raw)
    if linkedin:
        links["linkedin_url"] = linkedin
        meta["linkedin_url"] = {
            "confidence": 0.85,
            "evidence": _truncate(linkedin, 180),
        }

    portfolio = None
    portfolio_line = ""
    labelled = _find_labelled(
        all_lines,
        [
            r"portfolio",
            r"personal\s+website",
            r"website",
            r"github",
            r"blog",
        ],
        limit=30,
    )
    if labelled:
        value, line = labelled
        labelled_urls = _extract_urls(value)
        if labelled_urls:
            portfolio = labelled_urls[0]
            portfolio_line = line
        else:
            raw = value.split()[0].strip(" ,;")
            if "." in raw:
                raw = (
                    raw if raw.startswith(("http://", "https://")) else "https://" + raw
                )
                portfolio = safe_http_url(raw)
                portfolio_line = line
    if portfolio is None:
        portfolio = next((url for url in urls if not _is_linkedin(url)), None)
        portfolio_line = portfolio or ""
    if portfolio:
        links["portfolio_url"] = portfolio
        meta["portfolio_url"] = {
            "confidence": 0.7 if portfolio_line else 0.55,
            "evidence": _truncate(portfolio_line or portfolio, 180),
        }
    return links, meta


def _normalize_date_token(token: str) -> str | None:
    cleaned = token.strip().lower().replace(",", "")
    if cleaned in {"present", "current", "now"}:
        return "present"
    parts = cleaned.split()
    if len(parts) == 1 and re.fullmatch(r"\d{4}", parts[0]):
        return parts[0]
    if len(parts) == 2 and re.fullmatch(r"\d{4}", parts[1]):
        month_key = parts[0][:3]
        month = _MONTHS.get(month_key)
        if month:
            return f"{parts[1]}-{month:02d}"
    return None


def _date_range(fragment: str) -> tuple[str | None, str | None, str | None]:
    match = _DATE_RANGE_RE.search(fragment)
    if not match:
        return None, None, None
    start = _normalize_date_token(match.group("start"))
    end = _normalize_date_token(match.group("end"))
    return start, end, match.group(0)


def _clean_entry_title(value: str) -> str:
    title = _BULLET_RE.sub("", value).strip()
    title = re.sub(r"\s+", " ", title)
    title = re.sub(r"\s*\|\s*", " | ", title)
    title = title.strip(" -–—|,;:")
    return _truncate(title, 180)


def _looks_like_entry_title(value: str) -> bool:
    candidate = value.strip()
    if not candidate or len(candidate) > 140:
        return False
    if candidate.endswith(".") and len(candidate) > 60:
        return False
    return True


def _evidence_item(
    evidence_type: str,
    title: str,
    description: str = "",
    *,
    skills: list[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    url: str | None = None,
    confidence: float = 0.65,
    span: str = "",
) -> dict[str, Any]:
    return {
        "evidence_type": evidence_type,
        "title": _truncate(title or "Untitled experience", 160),
        "description": _truncate(description, 600) or None,
        "url": safe_http_url(url) if url else None,
        "skills_demonstrated": list(skills or [])[:10],
        "start_date": start_date,
        "end_date": end_date,
        "confidence": round(confidence, 2),
        "evidence_span": _truncate(span or title, 240),
    }


def _entry_heading(pending: list[str], before: str) -> str:
    parts: list[str] = []
    for raw in [*pending, before]:
        if _BULLET_RE.match(raw.strip()):
            continue
        cleaned = _clean_entry_title(raw)
        if not cleaned or not _looks_like_entry_title(cleaned):
            continue
        if len(cleaned) > 120:
            cleaned = _truncate(cleaned, 120)
        if cleaned.lower() not in {part.lower() for part in parts}:
            parts.append(cleaned)
    return " | ".join(parts[:2])


def _parse_experience_section(lines: list[str]) -> list[dict[str, Any]]:
    nonempty = [line.strip() for line in lines if line.strip()]
    items: list[dict[str, Any]] = []
    pending: list[str] = []
    index = 0
    while index < len(nonempty):
        line = nonempty[index]
        match = _DATE_RANGE_RE.search(line)
        if not match:
            pending.append(line)
            index += 1
            continue

        before = line[: match.start()].strip(" -–—|,;•()[]")
        after = line[match.end() :].strip(" -–—|,;•()[]")
        start, end, _ = _date_range(line)
        heading = _entry_heading(pending, before)
        pending = []
        description_parts: list[str] = [after] if after else []

        if not heading and index + 1 < len(nonempty):
            candidate = nonempty[index + 1]
            if (
                not _DATE_RANGE_RE.search(candidate)
                and not _BULLET_RE.match(candidate)
                and _looks_like_entry_title(_clean_entry_title(candidate))
            ):
                heading = _clean_entry_title(candidate)
                index += 1

        index += 1
        while index < len(nonempty):
            next_line = nonempty[index]
            if _DATE_RANGE_RE.search(next_line):
                break
            if (
                index + 1 < len(nonempty)
                and _DATE_RANGE_RE.search(nonempty[index + 1])
                and not _BULLET_RE.match(next_line)
                and not pending
                and not next_line.startswith(("-", "•", "*"))
            ):
                # Leave a role/company line immediately before the next date
                # range to start that next entry instead of describing this one.
                break
            description_parts.append(_BULLET_RE.sub("", next_line).strip(" -–—"))
            index += 1

        description = " ".join(part for part in description_parts if part)
        title = heading or "Work experience"
        items.append(
            _evidence_item(
                "informal_work",
                title,
                description,
                skills=_detect_skills_in_text(f"{title} {description}"),
                start_date=start,
                end_date=end,
                confidence=0.65,
                span=line,
            )
        )
    return [item for item in items if item["title"]]


def _split_blocks(lines: list[str]) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            if current:
                blocks.append(current)
                current = []
            continue
        if re.match(r"^[-•*▪◦·●‣]\s+", line):
            if current:
                blocks.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append(current)
    return blocks


def _block_text(block: list[str]) -> str:
    return " ".join(_BULLET_RE.sub("", line).strip() for line in block)


def _parse_project_blocks(lines: list[str], evidence_type: str) -> list[dict[str, Any]]:
    blocks = _split_blocks(lines)
    items: list[dict[str, Any]] = []
    for block in blocks:
        if not block:
            continue
        raw_text = _block_text(block)
        if not raw_text:
            continue
        first = _BULLET_RE.sub("", block[0]).strip()
        rest = " ".join(
            _BULLET_RE.sub("", line).strip() for line in block[1:] if line.strip()
        )
        urls = _extract_urls(raw_text)
        url = urls[0] if urls else None
        first_without_url = first
        for candidate_url in urls:
            first_without_url = first_without_url.replace(candidate_url, "")
        title = _clean_entry_title(first_without_url)
        description = rest
        if not description and len(block) == 1:
            description = ""
        elif not description:
            description = raw_text
        if not title:
            if not description.strip():
                # Contact links such as "Portfolio: https://..." are profile
                # links, not evidence entries.
                continue
            title = "Project" if evidence_type == "project" else "Portfolio item"
        start, end, _ = _date_range(raw_text)
        skills = _detect_skills_in_text(raw_text)
        items.append(
            _evidence_item(
                evidence_type,
                title,
                description,
                skills=skills,
                start_date=start,
                end_date=end,
                url=url,
                confidence=0.65,
                span=raw_text,
            )
        )
    return items


def _parse_certifications(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        cleaned = _BULLET_RE.sub("", line).strip()
        urls = _extract_urls(cleaned)
        url = urls[0] if urls else None
        title_text = cleaned
        for candidate_url in urls:
            title_text = title_text.replace(candidate_url, "")
        title = _clean_entry_title(title_text)
        if not title and url:
            title = _truncate(url, 160)
        if not title:
            continue
        start, end, _ = _date_range(cleaned)
        items.append(
            _evidence_item(
                "certification",
                title,
                _truncate(cleaned, 400),
                skills=_detect_skills_in_text(cleaned),
                start_date=start,
                end_date=end,
                url=url,
                confidence=0.7,
                span=cleaned,
            )
        )
    return items


def _extract_evidence(
    sections: dict[str, list[str]],
) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    if sections.get("experience"):
        evidence.extend(_parse_experience_section(sections["experience"]))
    if sections.get("projects"):
        evidence.extend(_parse_project_blocks(sections["projects"], "project"))
    if sections.get("certifications"):
        evidence.extend(_parse_certifications(sections["certifications"]))
    if sections.get("portfolio"):
        evidence.extend(_parse_project_blocks(sections["portfolio"], "portfolio_item"))

    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in evidence:
        key = (item["evidence_type"], item["title"].strip().lower())
        if not item["title"].strip() or key in seen:
            continue
        seen.add(key)
        deduped.append(item)
        if len(deduped) >= MAX_EVIDENCE_ITEMS:
            break
    return deduped


def parse_cv_text(text: str) -> dict[str, Any]:
    """Parse normalized CV text into editable profile suggestions."""
    sections, all_lines = _split_sections(text)
    all_text = "\n".join(all_lines)
    warnings: list[str] = []

    profile: dict[str, Any] = {}
    field_evidence: dict[str, dict[str, Any]] = {}

    full_name = _extract_full_name(all_lines)
    if full_name:
        value, confidence, evidence = full_name
        profile["full_name"] = value
        field_evidence["full_name"] = {
            "confidence": confidence,
            "evidence": evidence,
        }

    education = _extract_education(sections, all_lines)
    if education:
        value, confidence, evidence = education
        profile["education"] = value
        field_evidence["education"] = {
            "confidence": confidence,
            "evidence": evidence,
        }

    skills, skills_meta = _extract_skills(sections, all_text)
    if skills:
        profile["skills"] = skills
        field_evidence["skills"] = skills_meta

    evidence = _extract_evidence(sections)

    role = _extract_role(all_lines, evidence)
    if role:
        value, confidence, evidence_line = role
        profile["current_role"] = value
        field_evidence["current_role"] = {
            "confidence": confidence,
            "evidence": evidence_line,
        }

    experience_level = _extract_experience_level(all_lines)
    if experience_level:
        value, confidence, evidence_line = experience_level
        profile["experience_level"] = value
        field_evidence["experience_level"] = {
            "confidence": confidence,
            "evidence": evidence_line,
        }

    locations = _extract_locations(all_lines)
    if locations:
        values, confidence, evidence_line = locations
        profile["preferred_locations"] = values
        field_evidence["preferred_locations"] = {
            "confidence": confidence,
            "evidence": evidence_line,
        }

    career_goals = _extract_career_goals(sections, all_lines)
    if career_goals:
        value, confidence, evidence_line = career_goals
        profile["career_goals"] = value
        field_evidence["career_goals"] = {
            "confidence": confidence,
            "evidence": evidence_line,
        }

    links, links_meta = _extract_links(all_text, all_lines)
    for key, value in links.items():
        profile[key] = value
    field_evidence.update(links_meta)

    if not profile.get("skills"):
        warnings.append("No skills were detected; review the file or add them.")
    if not profile.get("education"):
        warnings.append("No education details were detected.")
    if not evidence:
        warnings.append("No work, project, or certification entries were detected.")
    if len(text) >= MAX_TEXT_CHARS:
        warnings.append("Only the first 50,000 characters of the CV were reviewed.")

    return {
        "profile": profile,
        "field_evidence": field_evidence,
        "evidence": evidence,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Apply reviewed import
# ---------------------------------------------------------------------------


def _validate_apply_payload(fields: dict[str, Any]) -> None:
    skills = fields.get("skills")
    if skills is not None:
        if not isinstance(skills, dict):
            raise CvImportError(422, "Skills must be a skill-to-confidence map.")
        if len(skills) > 100:
            raise CvImportError(422, "Too many skills to import at once (maximum 100).")
    name = fields.get("full_name")
    if name is not None:
        cleaned_name = str(name).strip()
        if not cleaned_name:
            raise CvImportError(422, "Please enter your full name.")
        if len(cleaned_name) > 255:
            raise CvImportError(422, "Full name is too long (maximum 255 characters).")
    for key in ("current_role", "education", "career_goals"):
        value = fields.get(key)
        if value is not None and len(str(value)) > (
            255 if key == "current_role" else 5000
        ):
            raise CvImportError(422, f"The {key.replace('_', ' ')} value is too long.")
    level = fields.get("experience_level")
    if level is not None:
        normalized = str(level).strip().lower()
        if normalized and normalized not in ALLOWED_EXPERIENCE_LEVELS:
            raise CvImportError(422, "Invalid experience level.")
    for key in ("linkedin_url", "portfolio_url"):
        value = fields.get(key)
        if value is not None and str(value).strip():
            if safe_http_url(str(value)) is None:
                raise CvImportError(
                    422, f"{key.replace('_', ' ').title()} must be a valid http(s) URL."
                )
    locations = fields.get("preferred_locations")
    if locations is not None:
        if not isinstance(locations, list) or len(locations) > 20:
            raise CvImportError(422, "Too many preferred locations.")
        for location in locations:
            if not isinstance(location, str) or len(location.strip()) > 80:
                raise CvImportError(422, "Invalid preferred location.")


def _normalize_evidence_items(
    evidence_items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if len(evidence_items) > MAX_EVIDENCE_APPLY:
        raise CvImportError(422, "Too many evidence items to import at once.")
    date_pattern = re.compile(
        r"^(?:present|\d{4}(?:-(?:0[1-9]|1[0-2]))?)$", re.IGNORECASE
    )
    normalized: list[dict[str, Any]] = []
    for raw in evidence_items:
        if not isinstance(raw, dict):
            raise CvImportError(422, "Invalid evidence item.")
        evidence_type = str(raw.get("evidence_type") or "").strip()
        if evidence_type not in ALLOWED_EVIDENCE_TYPES:
            raise CvImportError(422, "Invalid evidence type.")
        title = str(raw.get("title") or "").strip()
        if not title or len(title) > 255:
            raise CvImportError(
                422, "Evidence title is required and must be under 255 characters."
            )
        description = raw.get("description")
        if description is not None:
            description = str(description).strip()[:2000] or None
        url = raw.get("url")
        if url:
            url = safe_http_url(str(url))
            if url is None:
                raise CvImportError(422, "Evidence URL must be a valid http(s) URL.")
        else:
            url = None
        skills_list: list[str] = []
        raw_skills = raw.get("skills_demonstrated") or []
        if not isinstance(raw_skills, list):
            raise CvImportError(422, "Evidence skills must be a list.")
        if len(raw_skills) > 20:
            raise CvImportError(422, "Too many skills on one evidence item.")
        for skill in raw_skills:
            cleaned_skill = str(skill).strip()
            if (
                cleaned_skill
                and len(cleaned_skill) <= 60
                and cleaned_skill not in skills_list
            ):
                skills_list.append(cleaned_skill)
        start_date = raw.get("start_date")
        end_date = raw.get("end_date")
        for date_value in (start_date, end_date):
            if date_value is not None and str(date_value).strip():
                if not date_pattern.match(str(date_value).strip()):
                    raise CvImportError(
                        422, "Evidence dates must use YYYY-MM or present."
                    )
        start_date = str(start_date).strip() if start_date else None
        if start_date and start_date.lower() == "present":
            start_date = "present"
        end_date = str(end_date).strip() if end_date else None
        if end_date and end_date.lower() == "present":
            end_date = "present"
        try:
            confidence = float(raw.get("confidence", 0.65))
        except (TypeError, ValueError):
            confidence = 0.65
        confidence = max(0.0, min(1.0, confidence))
        normalized.append(
            {
                "evidence_type": evidence_type,
                "title": title,
                "description": description,
                "url": url,
                "skills_demonstrated": skills_list,
                "start_date": start_date,
                "end_date": end_date,
                "confidence": confidence,
            }
        )
    return normalized


def apply_cv_import(
    user: User,
    db: Session,
    *,
    fields: dict[str, Any],
    evidence_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply reviewed CV fields and evidence to the signed-in user's own profile."""
    from .auth_service import calculate_profile_completeness

    _validate_apply_payload(fields)
    normalized_evidence = _normalize_evidence_items(evidence_items)

    profile = user.profile
    if profile is None:
        profile = db.execute(
            select(UserProfile).where(UserProfile.user_id == user.id)
        ).scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user.id, skills={}, preferred_locations=[])
        db.add(profile)
        db.flush()

    updated_fields: list[str] = []

    if "full_name" in fields and fields["full_name"] is not None:
        cleaned_name = str(fields["full_name"]).strip()
        if cleaned_name != user.full_name:
            user.full_name = cleaned_name
            updated_fields.append("full_name")

    for key in ("current_role", "education", "career_goals"):
        if key not in fields or fields[key] is None:
            continue
        cleaned = str(fields[key]).strip()
        if not cleaned:
            continue
        if getattr(profile, key) != cleaned:
            setattr(profile, key, cleaned)
            updated_fields.append(key)

    if "experience_level" in fields and fields["experience_level"] is not None:
        level = str(fields["experience_level"]).strip().lower()
        if level and profile.experience_level != level:
            profile.experience_level = level
            updated_fields.append("experience_level")

    if "linkedin_url" in fields and fields["linkedin_url"] is not None:
        url = safe_http_url(str(fields["linkedin_url"]))
        if url and profile.linkedin_url != url:
            profile.linkedin_url = url
            updated_fields.append("linkedin_url")

    if "portfolio_url" in fields and fields["portfolio_url"] is not None:
        url = safe_http_url(str(fields["portfolio_url"]))
        if url and profile.portfolio_url != url:
            profile.portfolio_url = url
            updated_fields.append("portfolio_url")

    if "skills" in fields and fields["skills"]:
        new_skills: dict[str, float] = {}
        for raw_name, raw_confidence in fields["skills"].items():
            name = str(raw_name).strip()
            if not name or len(name) > 60:
                raise CvImportError(422, "Invalid skill name.")
            try:
                confidence = float(raw_confidence)
            except (TypeError, ValueError):
                confidence = 0.7
            confidence = max(0.0, min(1.0, confidence))
            new_skills[name] = round(confidence, 2)
        existing = dict(profile.skills or {})
        merged = {**existing, **new_skills}
        if merged != existing:
            profile.skills = merged
            updated_fields.append("skills")

    if "preferred_locations" in fields and fields["preferred_locations"]:
        cleaned_locations: list[str] = []
        for raw_location in fields["preferred_locations"]:
            location = str(raw_location).strip()
            if location and location not in cleaned_locations:
                cleaned_locations.append(location)
        if cleaned_locations:
            existing_locations = list(profile.preferred_locations or [])
            merged_locations = list(
                dict.fromkeys([*cleaned_locations, *existing_locations])
            )
            if merged_locations != existing_locations:
                profile.preferred_locations = merged_locations
                updated_fields.append("preferred_locations")

    existing_rows = db.execute(
        select(CandidateEvidence.evidence_type, CandidateEvidence.title).where(
            CandidateEvidence.user_id == user.id
        )
    ).all()
    seen = {(row[0], (row[1] or "").strip().lower()) for row in existing_rows}
    created = 0
    skipped = 0
    for item_data in normalized_evidence:
        key = (item_data["evidence_type"], item_data["title"].lower())
        if key in seen:
            skipped += 1
            continue
        item = CandidateEvidence(
            user_id=user.id,
            evidence_type=item_data["evidence_type"],
            title=item_data["title"],
            description=item_data["description"],
            url=item_data["url"],
            skills_demonstrated=item_data["skills_demonstrated"],
            start_date=item_data["start_date"],
            end_date=item_data["end_date"],
            source="cv_extracted",
        )
        db.add(item)
        db.flush()
        db.add(
            VerificationProvenance(
                evidence_id=item.id,
                evidence_source="cv_extracted",
                assessment_version=CV_IMPORT_VERSION,
                confidence=item_data["confidence"],
            )
        )
        seen.add(key)
        created += 1

    profile.profile_completeness = calculate_profile_completeness(user, profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    return {
        "message": "CV details imported into your profile.",
        "updated_fields": updated_fields,
        "evidence_created": created,
        "evidence_skipped": skipped,
        "profile_completeness": profile.profile_completeness,
        "full_name": user.full_name,
        "profile": {
            "current_role": profile.current_role,
            "experience_level": profile.experience_level,
            "education": profile.education,
            "skills": profile.skills,
            "career_goals": profile.career_goals,
            "preferred_locations": profile.preferred_locations,
            "salary_expectations": profile.salary_expectations,
            "linkedin_url": profile.linkedin_url,
            "portfolio_url": profile.portfolio_url,
            "profile_completeness": profile.profile_completeness,
            "job_alert_preferences": profile.job_alert_preferences,
            "notification_preferences": profile.notification_preferences,
            "updated_at": profile.updated_at.isoformat()
            if profile.updated_at
            else None,
        },
    }
