"""DS-08: match score is labeled as a fit score and is reproducible from its
stated parts (weights + components).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.ai_service import AIService


def _profile(**kw):
    base = dict(
        skills={},
        preferred_locations=[],
        experience_level=None,
        salary_expectations=None,
        current_role=None,
        career_goals=None,
        education=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def _job(**kw):
    base = dict(
        title_raw="",
        description_raw="",
        requirements_raw="",
        seniority=None,
        salary_min=None,
        salary_max=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_fit_score_present_and_reproducible() -> None:
    ai = AIService()
    profile = _profile(
        skills={"python": 1.0, "sql": 0.8},
        preferred_locations=["Nairobi"],
        experience_level="mid",
        salary_expectations={"min": 60_000, "max": 120_000},
    )
    job = _job(
        title_raw="Python Developer",
        description_raw="Python and SQL developer based in Nairobi.",
        seniority="mid",
        salary_min=70_000,
        salary_max=100_000,
    )
    first = ai.calculate_job_match_score(profile, job)
    second = ai.calculate_job_match_score(profile, job)

    # fit_score is the canonical labeled field.
    assert "fit_score" in first
    assert first["label"] == "fit_score"
    # Backward-compatible alias still present.
    assert first["fit_score"] == first["overall_score"]
    # Reproducible from the stated parts.
    assert first == second
    assert 0.0 <= first["fit_score"] <= 1.0


def test_fit_score_matches_weighted_components() -> None:
    ai = AIService()
    profile = _profile(
        skills={"python": 1.0},
        preferred_locations=["Nairobi"],
        experience_level="mid",
        salary_expectations={"min": 60_000, "max": 120_000},
    )
    job = _job(
        title_raw="Python Developer",
        description_raw="Python developer in Nairobi.",
        seniority="mid",
        salary_min=70_000,
        salary_max=100_000,
    )
    scores = ai.calculate_job_match_score(profile, job)
    weights = scores["weights_used"]

    expected = (
        scores["skill_match"] * weights["skill_match"]
        + scores["keyword_match"] * weights["keyword_match"]
        + scores["location_match"] * weights["location_match"]
        + scores["experience_match"] * weights["experience_match"]
        + scores["salary_match"] * weights["salary_match"]
    ) / sum(weights.values())

    assert scores["fit_score"] == pytest.approx(expected, abs=1e-6)
    assert sum(weights.values()) == pytest.approx(1.0)
