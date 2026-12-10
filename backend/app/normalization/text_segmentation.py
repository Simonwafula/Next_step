"""Recover field boundaries in scraped job text (AUD-27).

Several sources are stored as one glued block because the scraper collapses
HTML into a single line (``get_text(strip=True)``) and ingestion then runs
``" ".join(text.split())``. A myjobmag post arrives as
``...Experience2 - 4 yearsLocationNairobiJob Field...`` and a brightermonday
post as ``...Work Type:Full TimeWorking Hours:8 to 5Applicant Location:Kenya``,
so the line-based extraction rules never see a labelled line.

This module inserts boundaries only at a fixed vocabulary of field labels. It
never rewrites prose: a label is split out only when it is glued to a value or
to another label, which keeps the change deterministic and auditable.
"""

from __future__ import annotations

import re

# Longest labels first so "Applicant Location" is not read as "Location".
_FIELD_LABELS = (
    "job descriptions & requirements",
    "job description & requirements",
    "job descriptions and requirements",
    "job description and requirements",
    "minimum qualification",
    "min qualification",
    "experience level",
    "experience length",
    "language requirement",
    "application deadline",
    "applicant location",
    "employment type",
    "contract type",
    "working hours",
    "work location",
    "job location",
    "duty station",
    "work station",
    "job category",
    "job state",
    "job summary",
    "job purpose",
    "job field",
    "job title",
    "job type",
    "salary range",
    "closing date",
    "date posted",
    "work type",
    "reports to",
    "qualification",
    "qualifications",
    "experience",
    "salary",
    "deadline",
    "location",
    "country",
    "state",
    "city",
    "town",
    "position",
    "department",
    "employer",
    "company",
)

_LABEL = "(?:" + "|".join(re.escape(label) for label in _FIELD_LABELS) + ")"

# Section headings are split onto their own line but never given a colon: the
# text after them is another label, not their value.
_HEADINGS = {
    "job descriptions & requirements",
    "job description & requirements",
    "job descriptions and requirements",
    "job description and requirements",
}
_VALUE_LABEL = (
    "(?:"
    + "|".join(re.escape(label) for label in _FIELD_LABELS if label not in _HEADINGS)
    + ")"
)

# A label glued to the end of a value: "yearsLocationNairobi" or
# "TimeWorking Hours:8". Requires the label to be immediately followed by a
# colon or a value that starts with a capital/digit, so prose such as
# "our location remains" is left alone.
_GLUED_LABEL = re.compile(
    rf"(?<![\s\n])({_LABEL})(?=\s*(?::|[A-Z0-9]))",
    flags=re.IGNORECASE,
)

# A label that starts a line and is glued to its value: "LocationNairobi".
# Normalising to "Location: Nairobi" lets the labelled-line parsers work.
_LINE_LABEL = re.compile(
    rf"^[ \t]*({_VALUE_LABEL})\s*:?\s*(?=[A-Z0-9])",
    flags=re.IGNORECASE | re.MULTILINE,
)

_INVISIBLE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def segment_glued_fields(text: str | None) -> str:
    """Insert line boundaries at field labels glued into running text."""
    if not text:
        return text or ""
    segmented = _GLUED_LABEL.sub(r"\n\1", text)
    return _LINE_LABEL.sub(r"\1: ", segmented)


def clean_description(text: str | None) -> str | None:
    """Normalise scraped description text while keeping its line structure.

    Used instead of ``" ".join(text.split())`` so labelled lines survive to
    entity extraction, skills, and tasks. Whitespace inside a line is still
    collapsed and blank lines are dropped.
    """
    if not text:
        return None
    normalised = (
        str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    )
    normalised = _INVISIBLE.sub("", normalised)
    normalised = segment_glued_fields(normalised)
    lines = [" ".join(line.split()) for line in normalised.split("\n")]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned or None
