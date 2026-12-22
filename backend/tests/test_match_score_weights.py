"""AUD-36: honest match-score weighting and whole-token skill matching."""

from types import SimpleNamespace

import pytest

from app.services.ai_service import AIService


@pytest.fixture(scope="module")
def ai():
    return AIService()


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


def test_salary_only_match_does_not_score_100_when_skills_miss(ai):
    """Before AUD-36 zero-valued components were dropped from the average,
    so a job matching only on salary scored 1.0."""
    profile = _profile(
        skills={"python": 1.0},
        salary_expectations={"min": 50_000, "max": 90_000},
    )
    job = _job(
        title_raw="Accountant",
        description_raw="Prepare reports in Excel and SPSS.",
        salary_min=60_000,
        salary_max=80_000,
    )
    scores = ai.calculate_job_match_score(profile, job, user_keywords=["ledger"])
    assert scores["salary_match"] == 1.0
    assert scores["skill_match"] == 0.0
    assert scores["overall_score"] < 0.5


def test_missing_data_is_not_penalised(ai):
    profile = _profile(skills={"python": 1.0})
    job = _job(description_raw="Senior Python developer")
    scores = ai.calculate_job_match_score(profile, job, user_keywords=["python"])
    assert scores["overall_score"] == pytest.approx(1.0)


def test_fixed_salary_inside_expected_range_matches(ai):
    assert ai._match_salary_expectations({"min": 50, "max": 90}, 70, 70) == 1.0
    assert ai._match_salary_expectations({"min": 50, "max": 90}, 100, 100) == 0.0


@pytest.mark.parametrize(
    "text",
    [
        "We are recruiting a driver for our Nairobi office.",
        "Strong R&D background and a good attitude.",
        "Go to market strategy for agricultural products.",
        "Must know JavaScript.",
    ],
)
def test_no_substring_skill_false_positives(ai, text):
    found = ai.extract_skills_from_text(text)
    assert "r" not in found
    assert "go" not in found
    assert "java" not in found


@pytest.mark.parametrize(
    "text,skill",
    [
        ("Statistical analysis in R and Stata.", "r"),
        ("Backend services in Golang.", "go"),
        ("Experience with Go programming.", "go"),
        ("Embedded C++ developer", "c++"),
        ("Python, SQL; Excel", "python"),
        ("Python, SQL; Excel", "sql"),
    ],
)
def test_real_skill_mentions_still_found(ai, text, skill):
    assert skill in ai.extract_skills_from_text(text)
