"""Split explicit vacancy sections. All offsets refer to description_raw."""

import re
from dataclasses import dataclass, field
from datetime import date

VACANCY_HEADINGS = {
    "overview": {
        "job description",
        "job summary",
        "job purpose",
        "role overview",
        "about the role",
        "about the job",
        "job description and requirements",
        "job descriptions and requirements",
    },
    "duties": {
        "the role",
        "duties",
        "key duties",
        "responsibilities",
        "key responsibilities",
        "job responsibilities and professional areas",
        "duties and responsibilities",
        "key duties and responsibilities",
        "roles and responsibilities",
        "main responsibilities",
        "key accountabilities",
        "main activities",
        "mission description",
        "what you will do",
        "what you'll do",
    },
    "required": {
        "requirements",
        "job requirements",
        "requirements for appointment",
        "minimum requirements",
        "qualifications",
        "minimum qualifications",
        "application requirements",
        "academic background",
        "professional certification",
        "work experience",
        "what you'll bring",
        "education and experience",
        "qualifications and experience",
        "person specification",
        "required qualifications",
        "what you'll need",
        "what you will need",
        "what we're looking for",
    },
    "skills": {
        "skills",
        "key skills",
        "other skills and competencies",
        "skills and competencies",
        "required skills",
        "competencies",
        "key competencies",
        "key skills and personal attributes",
    },
    "preferred": {
        "preferred",
        "preferred qualifications",
        "preferred skills",
        "desired qualifications",
        "desirable",
        "nice to have",
    },
    "ignore": {
        "about us",
        "company profile",
        "about the company",
        "company overview",
        "about the employer",
        "benefits",
        "what we offer",
        "how to apply",
        "method of application",
        "application procedure",
        "related jobs",
        "log in and apply",
        "important safety tips",
        "application form",
        "don't keep share!",
    },
}
_KIND = {title: kind for kind, titles in VACANCY_HEADINGS.items() for title in titles}


def heading_variants(title: str) -> set[str]:
    return {title, title.replace("'", "’"), title.replace(" and ", " & ")}


_INLINE_TITLES = "|".join(
    re.escape(variant)
    for title in sorted(_KIND)
    for variant in sorted(heading_variants(title))
)
# Replace just one separator character so offsets still index description_raw.
_SECTION_BREAK = re.compile(
    rf"(?<=[.;!?)])[ \t](?=[ \t]*(?:{_INLINE_TITLES})[ \t]*:[ \t]*\S)", re.I
)
COMPANY_ABOUT = re.compile(
    r"about\s+(?!the (?:role|job)\s*:)[^:\n]{1,60}:\s*(?=\S)", re.I
)
_OPTIONAL = re.compile(
    r"\b(?:preferred|desirable|nice to have|(?:an?|added) (?:added )?(?:advantage|plus))\b",
    re.I,
)
_TENURES = {
    "full time": "Full Time",
    "part time": "Part Time",
    "contract": "Contract",
    "internship": "Internship",
    "temporary": "Temporary",
    "permanent": "Permanent",
}
_METADATA = {
    "job type",
    "employment type",
    "work type",
    "experience",
    "qualification",
    "date posted",
    "closing date",
    "safety notice",
    "location",
    "job field",
    "employer",
    "company",
}
CRITERIA = ("required", "skills", "preferred")


@dataclass
class Vacancy:
    groups: dict[str, list[dict]] = field(default_factory=dict)
    metadata: dict[str, dict] = field(default_factory=dict)

    def text(self, *kinds: str) -> str:
        return "\n".join(
            item["value"] for kind in kinds for item in self.groups.get(kind, [])
        )

    def masked(self, *kinds: str) -> str:
        """Keep evidence offsets stable when extracting from selected lines."""
        items = [item for kind in kinds for item in self.groups.get(kind, [])]
        parts = []
        cursor = 0
        for item in sorted(items, key=lambda row: row["start"]):
            gap = item["start"] - cursor
            if gap:
                parts.append(" " * (gap - 1) + "\n")
            parts.append(item["value"])
            cursor = item["end"]
        return "".join(parts)

    def requirements(self) -> str:
        blocks = []
        for kind, label in zip(CRITERIA, ("Requirements", "Skills", "Preferred")):
            if text := self.text(kind):
                blocks.append(label + "\n" + text)
        return "\n".join(blocks)


def _metadata(label: str, value: str) -> tuple[str, str] | None:
    if label in {"date posted", "closing date"}:
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return None
        return (
            "published_at" if label == "date posted" else "closing_date",
            day.isoformat(),
        )
    if label in {"job type", "employment type", "work type"}:
        tenure = _TENURES.get(value.lower().replace("-", " "))
        if tenure:
            return "tenure", tenure
    if label in {"experience", "safety notice", "qualification"}:
        return label.replace(" ", "_"), value
    return None


def split_vacancy(raw: str) -> Vacancy | None:
    """Only infer duties and criteria from explicit line headings."""
    result = Vacancy()
    active = "overview"
    found = False
    seen = set()
    for match in re.finditer(r"[^\r\n]+", _SECTION_BREAK.sub("\n", raw)):
        line = match[0].strip()
        if not line:
            continue
        key = line.rstrip(": ").casefold().replace("’", "'").replace("&", "and")
        if key.startswith("how to apply for "):
            active = "ignore"
            continue
        if key == "profile" and active == "duties":
            active = "required"
            continue
        if key == "essential" and active == "required":
            continue
        if key in _KIND:
            active = _KIND[key]
            found |= active != "ignore"
            continue
        label, sep, value = line.partition(":")
        label = label.strip().casefold().lstrip("• ")
        content_start = match.start()
        inline_kind = _KIND.get(label.replace("’", "'").replace("&", "and"))
        if sep and inline_kind:
            active = inline_kind
            found |= active != "ignore"
            content_start += match[0].index(":") + 1
            line = value.strip()
        elif COMPANY_ABOUT.match(line):
            active = "ignore"
        if active == "ignore":
            continue
        if (
            sep
            and label in _METADATA
            and not (active in CRITERIA and label in {"qualification", "experience"})
        ):
            value = value.strip()
            if value and (pair := _metadata(label, value)):
                name, normalized = pair
                start = match.start() + match[0].rindex(value)
                result.metadata[name] = dict(
                    value=normalized,
                    evidence=line,
                    confidence=0.95,
                    start=start,
                    end=start + len(value),
                )
            continue
        text = re.sub(r"^(?:[•*-]|\d+[.)])\s+", "", line).strip()
        kind = active
        if kind in CRITERIA and _OPTIONAL.search(text):
            kind = "preferred"
        if not text or (kind, text.casefold()) in seen:
            continue
        seen.add((kind, text.casefold()))
        start = raw.index(text, content_start, match.end())
        result.groups.setdefault(kind, []).append(
            dict(
                value=text,
                evidence=text,
                start=start,
                end=start + len(text),
                confidence=0.9,
                source="vacancy_section",
            )
        )
    return result if found and result.groups else None
