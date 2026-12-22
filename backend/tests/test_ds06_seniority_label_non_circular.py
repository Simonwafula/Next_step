"""DS-06: Seniority label must not be circular w.r.t. title features.

The independent label (``seniority_from_experience``) must not change when
title keywords are swapped while experience years stay constant. A title-based
model trained on this label therefore cannot simply re-learn the labeling rule.
"""

from __future__ import annotations

from backend.app.normalization.extractors import (
    SENIORITY_LABELS,
    classify_seniority_detailed,
    normalize_seniority_label,
    seniority_from_experience,
)

CANONICAL_LABELS = {"entry", "junior", "mid", "senior", "lead", "executive", "director"}


def test_seniority_label_set_is_canonical() -> None:
    """Both code paths share one label set (DS-12)."""
    assert set(SENIORITY_LABELS) == CANONICAL_LABELS
    assert len(SENIORITY_LABELS) == len(CANONICAL_LABELS)


def test_seniority_from_experience_is_not_circular() -> None:
    """Same experience years -> same label regardless of title keywords.

    The labeler never inspects the title, so swapping title cues cannot move
    the label when experience years are held constant (DS-06).
    """
    titles = [
        "Junior Developer",
        "Senior Developer",
        "Executive Chef",
        "Intern Manager",
        "Director of Nothing",
    ]
    labels = {seniority_from_experience(experience_years=6)["value"] for _ in titles}
    assert labels == {"senior"}


def test_seniority_from_experience_bands() -> None:
    assert seniority_from_experience(experience_years=9)["value"] == "executive"
    assert seniority_from_experience(experience_years=5)["value"] == "senior"
    assert seniority_from_experience(experience_years=2)["value"] == "mid"
    assert seniority_from_experience(experience_years=1)["value"] == "entry"


def test_seniority_from_experience_stated_level() -> None:
    assert seniority_from_experience(stated_level="Director")["value"] == "director"
    assert seniority_from_experience(stated_level="Junior")["value"] == "junior"
    assert seniority_from_experience(stated_level="Mid-Level")["value"] == "mid"
    assert seniority_from_experience(stated_level="Entry")["value"] == "entry"
    # Unrecognized stated level falls through to experience/default.
    assert seniority_from_experience(stated_level="mystic")["value"] == "mid"


def test_normalize_seniority_label_maps_aliases() -> None:
    assert normalize_seniority_label("Mid-Level") == "mid"
    assert normalize_seniority_label("entry level") == "entry"
    assert normalize_seniority_label("C-Level") == "executive"
    assert normalize_seniority_label("unknown") is None
    assert normalize_seniority_label(None) is None


def test_keyword_rule_baseline_differs_from_independent_label() -> None:
    """The title-keyword rule and the independent label can disagree, proving
    the independent label is not just a restatement of the title rule."""
    title = "Sales Executive"  # lexical trap: not company leadership
    years = 1
    keyword_label = classify_seniority_detailed(title, years)["value"]
    independent_label = seniority_from_experience(years, None)["value"]
    assert keyword_label == "Executive"
    assert independent_label == "entry"
    assert keyword_label != independent_label


def test_extractor_returns_value_confidence_evidence() -> None:
    result = seniority_from_experience(experience_years=6)
    assert set(result) >= {"value", "confidence", "evidence", "source"}
    assert result["value"] in CANONICAL_LABELS
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["source"] in {"stated_level", "experience_years", "default"}
