"""TODO-F02: complete profile fields, validation, completeness and suggestions."""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth_routes import router as auth_router
from app.api.user_routes import router as user_router
from app.db.database import get_db
from app.db.models import (
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleNorm,
    User,
    UserProfile,
)
from app.services.auth_service import auth_service, calculate_profile_completeness
from app.services.profile_fields import (
    EXPERIENCE_LABELS,
    MAX_LOCATIONS,
    ProfileFieldError,
    clean_certifications,
    clean_locations,
    clean_salary,
    clean_url,
    clean_experience,
    normalize_phone,
    validate_profile_update,
)
from app.services.cv_import_service import ALLOWED_EXPERIENCE_LEVELS
from app.services.profile_suggestions import build_profile_suggestions

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def _app(db_session_factory) -> FastAPI:
    app = FastAPI()
    app.include_router(auth_router, prefix="/api/auth")
    app.include_router(user_router, prefix="/api/users")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return app


def _seed_user(db_session_factory, *, email: str, phone: str | None = None) -> int:
    db = db_session_factory()
    user = User(
        uuid=f"f02-{email}",
        email=email,
        hashed_password="not-used",
        full_name="Profile Seeker",
        phone=phone,
        subscription_tier="basic",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, skills={}, preferred_locations=[]))
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _headers(user_id: int) -> dict[str, str]:
    token = auth_service.create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Validation rules
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0712 345 678", "+254712345678"),
        ("+254 712-345-678", "+254712345678"),
        ("254712345678", "+254712345678"),
        ("0110 000 000", "+254110000000"),
        ("+447700900123", "+447700900123"),
        ("", None),
        (None, None),
    ],
)
def test_phone_numbers_normalise_to_international_format(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw", ["12345", "07123", "+12", "phone me", "+25471234567890123"]
)
def test_invalid_phone_numbers_are_rejected(raw):
    with pytest.raises(ProfileFieldError, match="Phone number"):
        normalize_phone(raw)


def test_linkedin_and_portfolio_urls_are_checked():
    assert (
        clean_url("linkedin.com/in/jane", "LinkedIn URL", host="linkedin.com")
        == "https://linkedin.com/in/jane"
    )
    assert (
        clean_url(
            "https://ke.linkedin.com/in/jane", "LinkedIn URL", host="linkedin.com"
        )
        == "https://ke.linkedin.com/in/jane"
    )
    with pytest.raises(ProfileFieldError, match="must be a linkedin.com link"):
        clean_url("https://example.com/in/jane", "LinkedIn URL", host="linkedin.com")
    with pytest.raises(ProfileFieldError, match="full web address"):
        clean_url("javascript:alert(1)", "Portfolio URL")
    with pytest.raises(ProfileFieldError, match="full web address"):
        clean_url("https://user:pw@example.com", "Portfolio URL")
    assert clean_url("  ", "Portfolio URL") is None
    assert clean_url("https://github.com/jane", "Portfolio URL") == (
        "https://github.com/jane"
    )


def test_experience_levels_are_the_canonical_seniority_values():
    assert set(EXPERIENCE_LABELS) == set(ALLOWED_EXPERIENCE_LEVELS)
    assert clean_experience("Junior") == "junior"
    assert clean_experience("") is None
    with pytest.raises(ProfileFieldError, match="Choose an experience level"):
        clean_experience("intern")


def test_dashboard_experience_options_match_canonical_levels():
    html = (FRONTEND / "dashboard.html").read_text(encoding="utf-8")
    for select_id in ("profileExperience", "cvExperience"):
        block = re.search(
            rf'<select id="{select_id}">(.*?)</select>', html, flags=re.DOTALL
        ).group(1)
        values = re.findall(r'<option value="([a-z]+)"', block)
        assert set(values) == set(ALLOWED_EXPERIENCE_LEVELS), select_id


def test_locations_and_certifications_are_deduplicated_and_bounded():
    assert clean_locations(["Nairobi", " nairobi ", "Nakuru", ""]) == [
        "Nairobi",
        "Nakuru",
    ]
    with pytest.raises(ProfileFieldError, match="at most"):
        clean_locations([f"Town {i}" for i in range(MAX_LOCATIONS + 1)])
    with pytest.raises(ProfileFieldError, match="must be a list"):
        clean_locations("Nairobi")
    assert clean_certifications(["CPA", "cpa", "Google Data Analytics"]) == [
        "CPA",
        "Google Data Analytics",
    ]
    with pytest.raises(ProfileFieldError, match="characters or fewer"):
        clean_certifications(["x" * 121])


def test_salary_expectations_keep_only_set_values_and_order_the_range():
    assert clean_salary({"min": "120,000", "max": None}) == {
        "currency": "KES",
        "min": 120000,
    }
    assert clean_salary({"min": "", "max": ""}) == {}
    assert clean_salary(None) is None
    for invalid in ("NaN", "Infinity", 10**500):
        with pytest.raises(ProfileFieldError):
            clean_salary({"min": invalid})
    with pytest.raises(ProfileFieldError, match="at least the minimum"):
        clean_salary({"min": 200000, "max": 100000})
    with pytest.raises(ProfileFieldError, match="between 0"):
        clean_salary({"min": -5})
    with pytest.raises(ProfileFieldError, match="KES or USD"):
        clean_salary({"min": 1000, "currency": "EUR"})


def test_validate_profile_update_rejects_unknown_fields_and_empty_names():
    with pytest.raises(ProfileFieldError, match="Unknown profile field"):
        validate_profile_update({"email": "other@example.com"})
    with pytest.raises(ProfileFieldError, match="full name"):
        validate_profile_update({"full_name": "   "})
    cleaned = validate_profile_update({"current_role": "", "career_goals": None})
    assert cleaned == {"current_role": None, "career_goals": None}


# ---------------------------------------------------------------------------
# API round trip, auth and isolation
# ---------------------------------------------------------------------------


def test_every_profile_field_round_trips_through_get_and_put(db_session_factory):
    user_id = _seed_user(db_session_factory, email="roundtrip@example.com")
    app = _app(db_session_factory)
    payload = {
        "full_name": "  Jane Doe ",
        "phone": "0712 345 678",
        "current_role": "Data Analyst",
        "experience_level": "junior",
        "education": "BSc Economics",
        "skills": {"Excel": 0.9, "SQL": 0.7},
        "career_goals": "Lead an analytics team",
        "preferred_locations": ["Nairobi", "Nakuru"],
        "salary_expectations": {"min": 90000, "max": 120000, "currency": "KES"},
        "certifications": ["Google Data Analytics"],
        "linkedin_url": "linkedin.com/in/janedoe",
        "portfolio_url": "https://janedoe.example",
    }
    with TestClient(app) as client:
        saved = client.put("/api/auth/profile", json=payload, headers=_headers(user_id))
        assert saved.status_code == 200, saved.text
        assert saved.json()["profile_completeness"] == 100.0

        profile = client.get("/api/auth/profile", headers=_headers(user_id)).json()

    assert profile["phone"] == "+254712345678"
    assert profile["current_role"] == "Data Analyst"
    assert profile["experience_level"] == "junior"
    assert profile["education"] == "BSc Economics"
    assert profile["skills"] == {"Excel": 0.9, "SQL": 0.7}
    assert profile["career_goals"] == "Lead an analytics team"
    assert profile["preferred_locations"] == ["Nairobi", "Nakuru"]
    assert profile["salary_expectations"] == {
        "currency": "KES",
        "min": 90000,
        "max": 120000,
    }
    assert profile["certifications"] == ["Google Data Analytics"]
    assert profile["linkedin_url"] == "https://linkedin.com/in/janedoe"
    assert profile["portfolio_url"] == "https://janedoe.example"
    assert profile["profile_completeness"] == 100.0

    db = db_session_factory()
    assert db.get(User, user_id).full_name == "Jane Doe"
    db.close()


def test_clearing_fields_and_invalid_input(db_session_factory):
    user_id = _seed_user(
        db_session_factory, email="clear@example.com", phone="+254700000001"
    )
    app = _app(db_session_factory)
    headers = _headers(user_id)
    with TestClient(app) as client:
        client.put(
            "/api/auth/profile",
            json={"preferred_locations": ["Mombasa"], "certifications": ["CPA"]},
            headers=headers,
        )
        cleared = client.put(
            "/api/auth/profile",
            json={
                "phone": "",
                "preferred_locations": [],
                "certifications": [],
                "salary_expectations": {},
                "portfolio_url": "",
            },
            headers=headers,
        )
        assert cleared.status_code == 200, cleared.text
        profile = client.get("/api/auth/profile", headers=headers).json()
        assert profile["phone"] is None
        assert profile["preferred_locations"] == []
        assert profile["certifications"] == []
        assert profile["salary_expectations"] == {}
        assert profile["portfolio_url"] is None

        bad = client.put(
            "/api/auth/profile",
            json={"current_role": "Analyst", "linkedin_url": "https://example.com/me"},
            headers=headers,
        )
        assert bad.status_code == 422
        assert bad.json()["detail"] == "LinkedIn URL must be a linkedin.com link."

        bad_level = client.put(
            "/api/auth/profile", json={"experience_level": "guru"}, headers=headers
        )
        assert bad_level.status_code == 422
        assert "experience level" in bad_level.json()["detail"]


def test_failed_save_leaves_the_stored_profile_unchanged(db_session_factory):
    user_id = _seed_user(db_session_factory, email="atomic@example.com")
    app = _app(db_session_factory)
    headers = _headers(user_id)
    with TestClient(app) as client:
        client.put(
            "/api/auth/profile",
            json={"current_role": "Analyst", "phone": "0712345678"},
            headers=headers,
        )
        rejected = client.put(
            "/api/auth/profile",
            json={"current_role": "Engineer", "phone": "12"},
            headers=headers,
        )
        assert rejected.status_code == 422
        profile = client.get("/api/auth/profile", headers=headers).json()
    assert profile["current_role"] == "Analyst"
    assert profile["phone"] == "+254712345678"


def test_profile_and_suggestions_require_a_signed_in_user(db_session_factory):
    _seed_user(db_session_factory, email="anon@example.com")
    app = _app(db_session_factory)
    with TestClient(app) as client:
        assert client.get("/api/auth/profile").status_code == 401
        assert (
            client.put("/api/auth/profile", json={"current_role": "x"}).status_code
            == 401
        )
        assert client.get("/api/users/profile-suggestions").status_code == 401


def test_each_seeker_only_reads_and_writes_their_own_profile(db_session_factory):
    first = _seed_user(db_session_factory, email="first@example.com")
    second = _seed_user(db_session_factory, email="second@example.com")
    app = _app(db_session_factory)
    with TestClient(app) as client:
        client.put(
            "/api/auth/profile",
            json={"current_role": "Nurse", "phone": "0722000111"},
            headers=_headers(first),
        )
        other = client.get("/api/auth/profile", headers=_headers(second)).json()
    assert other["current_role"] is None
    assert other["phone"] is None


# ---------------------------------------------------------------------------
# Completeness
# ---------------------------------------------------------------------------


def test_completeness_counts_the_new_fields(db_session_factory):
    db = db_session_factory()
    user = User(
        uuid="complete-user",
        email="complete@example.com",
        hashed_password="x",
        full_name="Complete",
        phone="+254712345678",
    )
    profile = UserProfile(
        skills={"SQL": 0.8},
        preferred_locations=["Nairobi"],
        current_role="Analyst",
        experience_level="mid",
        education="BSc",
        career_goals="Grow",
        salary_expectations={"min": 1000},
        certifications=["CPA"],
        portfolio_url="https://example.com",
    )
    db.add(user)
    db.flush()
    profile.user = user
    assert calculate_profile_completeness(user, profile) == 100.0

    profile.certifications = []
    profile.portfolio_url = None
    assert calculate_profile_completeness(user, profile) == 83.3
    db.close()


# ---------------------------------------------------------------------------
# Grounded suggestions
# ---------------------------------------------------------------------------


def _seed_market(db_session_factory, *, now: datetime) -> None:
    db = db_session_factory()
    acme = Organization(name="Acme Analytics", sector="technology", verified=True)
    nairobi = Location(country="Kenya", region="Nairobi", city="Nairobi", raw="Nairobi")
    nakuru = Location(country="Kenya", region="Nakuru", city="Nakuru", raw="Nakuru")
    analyst = TitleNorm(
        family="data_analytics", canonical_title="Data Analyst", aliases={}
    )
    reporting = TitleNorm(
        family="reporting", canonical_title="Reporting Analyst", aliases={}
    )
    excel = Skill(name="Excel")
    sql = Skill(name="SQL")
    python = Skill(name="Python")
    db.add_all([acme, nairobi, nakuru, analyst, reporting, excel, sql, python])
    db.flush()

    def job(idx, *, title, location, days_old=1, active=True, salary=None, norm=None):
        row = JobPost(
            source="test",
            url=f"https://example.com/f02/{idx}",
            url_hash=f"f02-{idx}",
            title_raw=title,
            org_id=acme.id,
            location_id=location.id,
            title_norm_id=(norm or analyst).id,
            first_seen=now - timedelta(days=days_old),
            is_active=active,
            salary_min=salary[0] if salary else None,
            salary_max=salary[1] if salary else None,
            currency="KES" if salary else None,
            description_raw="Private recruiter note: send CVs to hr@acme.example",
        )
        db.add(row)
        db.flush()
        return row

    jobs = [
        job(1, title="Data Analyst", location=nairobi, salary=(100000, 140000)),
        job(2, title="Data Analyst", location=nairobi, salary=(110000, 150000)),
        job(3, title="Data Analyst", location=nairobi),
        job(4, title="Data Analyst", location=nakuru),
        job(5, title="Reporting Analyst", location=nairobi, norm=reporting),
        job(6, title="Old Analyst", location=nairobi, days_old=120),
        job(7, title="Closed Analyst", location=nairobi, active=False),
    ]
    for item in jobs[:5]:
        db.add(JobSkill(job_post_id=item.id, skill_id=excel.id, confidence=0.9))
    for item in jobs[:3]:
        db.add(JobSkill(job_post_id=item.id, skill_id=sql.id, confidence=0.9))
    db.add(JobSkill(job_post_id=jobs[0].id, skill_id=python.id, confidence=0.9))
    db.add(JobSkill(job_post_id=jobs[5].id, skill_id=python.id, confidence=0.9))
    db.commit()
    db.close()


def test_suggestions_are_counts_from_active_recent_postings(db_session_factory):
    now = datetime.utcnow()
    _seed_market(db_session_factory, now=now)
    db = db_session_factory()
    profile = UserProfile(
        user_id=1,
        current_role="Data Analyst",
        experience_level="junior",
        skills={"SQL": 0.9},
        preferred_locations=["Nairobi"],
    )
    result = build_profile_suggestions(db, profile, now=now)
    db.close()

    assert result["sample_size"] == 5
    assert result["window_days"] == 60
    assert result["notes"][0].startswith("Based on 5 active postings")
    assert "treat these as indicative" in " ".join(result["notes"])

    roles = {item["value"]: item for item in result["roles"]}
    assert roles["Data Analyst"]["count"] == 4
    assert "Old Analyst" not in roles

    skills = {item["value"]: item for item in result["skills"]}
    assert "SQL" not in skills, "skills the seeker already lists are not suggested"
    assert skills["Excel"]["count"] == 5
    assert skills["Excel"]["share_pct"] == 100.0
    assert "Python" in skills and skills["Python"]["count"] == 1
    assert skills["Python"]["low_confidence"] is True

    locations = {item["value"]: item for item in result["locations"]}
    assert locations["Nairobi"]["count"] == 4
    assert locations["Nairobi"]["selected"] is True
    assert locations["Nakuru"]["selected"] is False

    opportunities = result["opportunities"]
    assert opportunities["new_this_week"] == 5
    assert opportunities["role_matches"] == 4
    assert opportunities["role_location_matches"] == 3


def test_salary_is_only_offered_when_posted_rows_back_the_role(db_session_factory):
    now = datetime.utcnow()
    _seed_market(db_session_factory, now=now)
    db = db_session_factory()
    profile = UserProfile(user_id=1, current_role="Data Analyst", skills={})
    result = build_profile_suggestions(db, profile, now=now)
    db.close()

    salary = result["salary"]
    assert salary["available"] is True
    assert salary["currency"] == "KES"
    assert salary["sample_size"] == 2
    assert salary["low_confidence"] is True
    assert salary["min"] <= salary["median"] <= salary["max"]

    db = db_session_factory()
    no_role = build_profile_suggestions(db, UserProfile(user_id=1, skills={}), now=now)
    unknown = build_profile_suggestions(
        db, UserProfile(user_id=1, current_role="Pastry Chef", skills={}), now=now
    )
    db.close()
    assert no_role["salary"]["available"] is False
    assert "Add a current or target role" in no_role["salary"]["reason"]
    assert unknown["salary"]["available"] is False
    assert "No posted salaries" in unknown["salary"]["reason"]


def test_suggestions_empty_state_is_explicit(db_session_factory):
    db = db_session_factory()
    result = build_profile_suggestions(db, None)
    db.close()
    assert result["sample_size"] == 0
    assert (
        result["roles"] == [] and result["skills"] == [] and result["locations"] == []
    )
    assert "no suggestions yet" in result["notes"][0]
    assert result["salary"]["available"] is False
    assert result["opportunities"]["role_matches"] is None


def test_suggestions_endpoint_filters_and_hides_personal_data(db_session_factory):
    now = datetime.utcnow()
    _seed_market(db_session_factory, now=now)
    user_id = _seed_user(db_session_factory, email="private-seeker@example.com")
    app = _app(db_session_factory)
    with TestClient(app) as client:
        client.put(
            "/api/auth/profile",
            json={"current_role": "Data Analyst", "phone": "0712345678"},
            headers=_headers(user_id),
        )
        response = client.get(
            "/api/users/profile-suggestions?q=exc", headers=_headers(user_id)
        )
        full = client.get("/api/users/profile-suggestions", headers=_headers(user_id))
    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["value"] for item in body["skills"]] == ["Excel"]
    assert body["roles"] == []

    serialized = json.dumps(full.json())
    assert "private-seeker@example.com" not in serialized
    assert "0712345678" not in serialized
    assert "hr@acme.example" not in serialized
    assert "Profile Seeker" not in serialized


def test_suggestion_chips_are_built_with_text_content_only():
    js = (FRONTEND / "js" / "dashboard-ui.js").read_text(encoding="utf-8")
    assert "/users/profile-suggestions" in js
    for name in ("buildSuggestionChip", "fillSuggestionChips", "fillSuggestionRows"):
        body = re.search(rf"const {name} = .*?\n}};", js, flags=re.DOTALL).group(0)
        assert "innerHTML" not in body, name
    chip = re.search(r"const buildSuggestionChip = .*?\n};", js, flags=re.DOTALL).group(
        0
    )
    assert "label.textContent = item.value" in chip
    assert "onclick" not in js


def test_profile_form_exposes_every_f02_field_without_inline_handlers():
    html = (FRONTEND / "dashboard.html").read_text(encoding="utf-8")
    for field_id in (
        "profilePhone",
        "profileCertifications",
        "profileLocations",
        "profileSalaryMin",
        "profileSalaryMax",
        "profilePortfolio",
        "profileLinkedin",
        "suggestRoles",
        "suggestSkills",
        "suggestLocations",
        "suggestOpportunities",
        "suggestSalary",
        "cvSuggestChips",
    ):
        assert f'id="{field_id}"' in html, field_id
    assert "onclick=" not in html
    assert 'id="profileLocation"' not in html
    assert "Expected monthly salary" in html
