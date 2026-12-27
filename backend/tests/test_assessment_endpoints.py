from datetime import datetime
from uuid import uuid4

import pytest
from app.api.routes import api_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import (
    AssessmentQuestion,
    AssessmentSessionAnswer,
    CandidateShortlist,
    CandidateShortlistEntry,
    EmployerAccount,
    EmployerUser,
    JobApplication,
    JobPost,
    Organization,
    RoleSkillBaseline,
    Skill,
    User,
)
from app.services.auth_service import get_current_user
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import joinedload


def _create_test_app(db_session_factory, current_user_id: int) -> FastAPI:
    app = FastAPI()
    app.include_router(api_router, prefix="/api")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.execute(
                select(User)
                .options(joinedload(User.profile))
                .where(User.id == current_user_id)
            ).scalar_one()
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


def _create_user(db_session_factory, email: str) -> int:
    db = db_session_factory()
    user = User(
        uuid=f"test-{uuid4()}",
        email=email,
        hashed_password="not-used",
        full_name=email.split("@")[0],
        subscription_tier="professional",
        subscription_expires=datetime(2099, 1, 1),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


@pytest.fixture()
def professional_user(db_session_factory):
    db = db_session_factory()
    user = User(
        uuid="assess-pro-user",
        email="assess.pro@example.com",
        hashed_password="not-used",
        full_name="Assess Pro",
        subscription_tier="professional",
        subscription_expires=datetime(2099, 1, 1),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


@pytest.fixture()
def seeded_role_family(db_session_factory):
    """Seed RoleSkillBaseline + Skill rows for 'data analyst'."""
    db = db_session_factory()
    for skill_name, share in [
        ("SQL", 0.85),
        ("Python", 0.72),
        ("Excel", 0.68),
        ("Power BI", 0.55),
        ("Reporting", 0.50),
    ]:
        db.add(
            RoleSkillBaseline(
                role_family="data analyst",
                skill_name=skill_name,
                skill_share=share,
                low_confidence=False,
                count_total_jobs_used=50,
            )
        )
        db.add(Skill(name=skill_name, aliases={}))
    db.commit()
    db.close()


def _create_admin(
    db_session_factory, monkeypatch, email: str = "admin.assess@example.com"
) -> int:
    admin_id = _create_user(db_session_factory, email)
    monkeypatch.setattr(settings, "ADMIN_EMAILS", email)
    return admin_id


def _anonymous_app(db_session_factory) -> FastAPI:
    app = FastAPI()
    app.include_router(api_router, prefix="/api")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return app


def test_seed_questions_creates_question_bank(
    db_session_factory, monkeypatch, seeded_role_family
):
    admin_id = _create_admin(db_session_factory, monkeypatch)
    app = _create_test_app(db_session_factory, admin_id)

    with TestClient(app) as client:
        response = client.post(
            "/api/admin/assessment/seed-questions?role_family=data+analyst"
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["questions_created"] > 0
    assert payload["role_family"] == "data analyst"


def test_seed_and_qa_require_admin(
    db_session_factory, monkeypatch, professional_user, seeded_role_family
):
    ordinary_app = _create_test_app(db_session_factory, professional_user)
    anonymous_app = _anonymous_app(db_session_factory)

    with TestClient(ordinary_app) as client:
        seed = client.post(
            "/api/admin/assessment/seed-questions?role_family=data+analyst"
        )
        qa = client.get(
            "/api/admin/assessment/verification-qa?role_family=data+analyst"
        )

    assert seed.status_code == 403, seed.text
    assert qa.status_code == 403, qa.text
    with TestClient(anonymous_app) as client:
        anon_seed = client.post(
            "/api/admin/assessment/seed-questions?role_family=data+analyst"
        )
        anon_qa = client.get(
            "/api/admin/assessment/verification-qa?role_family=data+analyst"
        )

    assert anon_seed.status_code == 401, anon_seed.text
    assert anon_qa.status_code == 401, anon_qa.text
    db = db_session_factory()
    try:
        question_count = db.query(AssessmentQuestion).count()
    finally:
        db.close()
    assert question_count == 0


def test_start_assessment_returns_questions(
    db_session_factory, professional_user, seeded_role_family
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        response = client.post(
            "/api/assessment/start",
            json={"role_family": "data analyst"},
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["session_id"] > 0
    assert payload["question_count"] > 0
    assert isinstance(payload["questions"], list)
    first_q = payload["questions"][0]
    assert "question_text" in first_q
    assert len(first_q["options"]) == 4


def test_submit_answer_does_not_leak_correctness(
    db_session_factory, professional_user, seeded_role_family
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        first_q = session["questions"][0]

        response = client.post(
            f"/api/assessment/{session_id}/answer",
            json={"question_id": first_q["id"], "selected_index": 0},
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert "is_correct" not in payload
    assert payload == {"question_id": first_q["id"], "recorded": True}
    db = db_session_factory()
    try:
        stored = db.execute(
            select(AssessmentSessionAnswer).where(
                AssessmentSessionAnswer.session_id == session_id,
                AssessmentSessionAnswer.question_id == first_q["id"],
            )
        ).scalar_one()
        assert stored.is_correct is True
    finally:
        db.close()


def test_repeat_answer_rejected_and_stored_answer_unchanged(
    db_session_factory, professional_user, seeded_role_family
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        first_q = session["questions"][0]
        first = client.post(
            f"/api/assessment/{session_id}/answer",
            json={"question_id": first_q["id"], "selected_index": 0},
        )
        second = client.post(
            f"/api/assessment/{session_id}/answer",
            json={"question_id": first_q["id"], "selected_index": 1},
        )

    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    db = db_session_factory()
    try:
        answers = (
            db.execute(
                select(AssessmentSessionAnswer).where(
                    AssessmentSessionAnswer.session_id == session_id,
                    AssessmentSessionAnswer.question_id == first_q["id"],
                )
            )
            .scalars()
            .all()
        )
        assert len(answers) == 1
        assert answers[0].selected_index == 0
        assert answers[0].is_correct is True
    finally:
        db.close()


@pytest.mark.parametrize("bad_index", [-1, 4, 99])
def test_answer_rejects_out_of_range_selected_index(
    db_session_factory, professional_user, seeded_role_family, bad_index
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        first_q = session["questions"][0]
        response = client.post(
            f"/api/assessment/{session_id}/answer",
            json={"question_id": first_q["id"], "selected_index": bad_index},
        )

    assert response.status_code == 422, response.text
    db = db_session_factory()
    try:
        stored = (
            db.execute(
                select(AssessmentSessionAnswer).where(
                    AssessmentSessionAnswer.session_id == session_id
                )
            )
            .scalars()
            .all()
        )
        assert stored == []
    finally:
        db.close()


def test_complete_assessment_returns_score_and_level(
    db_session_factory, professional_user, seeded_role_family
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]

        # Answer all questions correctly (index 0 is always correct in seeded data)
        for q in session["questions"]:
            client.post(
                f"/api/assessment/{session_id}/answer",
                json={"question_id": q["id"], "selected_index": 0},
            )

        response = client.post(f"/api/assessment/{session_id}/complete")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["score"] == 1.0
    assert payload["level"] == "advanced"
    assert payload["is_certified"] is True
    assert "percentile" in payload


def test_verification_summary_reflects_completed_assessment(
    db_session_factory, professional_user, seeded_role_family
):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        # Complete an assessment first
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        for q in session["questions"]:
            client.post(
                f"/api/assessment/{session_id}/answer",
                json={"question_id": q["id"], "selected_index": 0},
            )
        client.post(f"/api/assessment/{session_id}/complete")

        response = client.get(f"/api/candidates/{professional_user}/verification")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["user_id"] == professional_user
    assert len(payload["assessments"]) == 1
    assert payload["assessments"][0]["role_family"] == "data analyst"
    assert payload["has_certified_skills"] is True


def test_verification_qa_reports_readiness(
    db_session_factory, monkeypatch, seeded_role_family
):
    admin_id = _create_admin(db_session_factory, monkeypatch)
    app = _create_test_app(db_session_factory, admin_id)

    with TestClient(app) as client:
        # Seed first, then check QA
        seeded = client.post(
            "/api/admin/assessment/seed-questions?role_family=data+analyst"
        )
        assert seeded.status_code == 200, seeded.text
        response = client.get(
            "/api/admin/assessment/verification-qa?role_family=data+analyst"
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["role_family"] == "data analyst"
    assert "ready_for_launch" in payload
    assert "baseline" in payload
    assert "question_bank" in payload


def test_unknown_role_family_returns_error(db_session_factory, professional_user):
    app = _create_test_app(db_session_factory, professional_user)

    with TestClient(app) as client:
        response = client.post(
            "/api/assessment/start",
            json={"role_family": "nonexistent-role-xyz"},
        )

    assert response.status_code == 422


def _complete_assessment_for(
    user_id: int, db_session_factory, seeded_role_family
) -> int:
    app = _create_test_app(db_session_factory, user_id)
    with TestClient(app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        for question in session["questions"]:
            answer = client.post(
                f"/api/assessment/{session_id}/answer",
                json={"question_id": question["id"], "selected_index": 0},
            )
            assert answer.status_code == 200, answer.text
        completed = client.post(f"/api/assessment/{session_id}/complete")
    assert completed.status_code == 200, completed.text
    return session_id


def test_cross_user_submit_answer_rejected_and_does_not_write(
    db_session_factory, professional_user, seeded_role_family
):
    attacker_id = _create_user(db_session_factory, "attacker.answer@example.com")

    victim_app = _create_test_app(db_session_factory, professional_user)
    with TestClient(victim_app) as client:
        session = client.post(
            "/api/assessment/start", json={"role_family": "data analyst"}
        ).json()
        session_id = session["session_id"]
        question_id = session["questions"][0]["id"]

    attacker_app = _create_test_app(db_session_factory, attacker_id)
    with TestClient(attacker_app) as client:
        response = client.post(
            f"/api/assessment/{session_id}/answer",
            json={"question_id": question_id, "selected_index": 0},
        )

    assert response.status_code == 404, response.text
    db = db_session_factory()
    try:
        answers = (
            db.execute(
                select(AssessmentSessionAnswer).where(
                    AssessmentSessionAnswer.session_id == session_id
                )
            )
            .scalars()
            .all()
        )
    finally:
        db.close()
    assert answers == []


def test_cross_user_verification_summary_forbidden(
    db_session_factory, professional_user, seeded_role_family
):
    attacker_id = _create_user(db_session_factory, "attacker.read@example.com")
    _complete_assessment_for(professional_user, db_session_factory, seeded_role_family)

    attacker_app = _create_test_app(db_session_factory, attacker_id)
    with TestClient(attacker_app) as client:
        forbidden = client.get(f"/api/candidates/{professional_user}/verification")
        own = client.get(f"/api/candidates/{attacker_id}/verification")

    assert forbidden.status_code == 404, forbidden.text
    assert own.status_code == 200, own.text
    assert own.json()["user_id"] == attacker_id


def test_admin_can_read_verification_summary(
    db_session_factory, professional_user, seeded_role_family, monkeypatch
):
    admin_id = _create_user(db_session_factory, "admin.probe@example.com")
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "admin.probe@example.com")
    _complete_assessment_for(professional_user, db_session_factory, seeded_role_family)

    admin_app = _create_test_app(db_session_factory, admin_id)
    with TestClient(admin_app) as client:
        response = client.get(f"/api/candidates/{professional_user}/verification")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["user_id"] == professional_user
    assert len(payload["assessments"]) == 1


def test_employer_can_read_shortlisted_candidate_verification(
    db_session_factory, professional_user, seeded_role_family
):
    employer_id = _create_user(db_session_factory, "employer.shortlist@example.com")
    db = db_session_factory()
    org = Organization(name=f"Probe Org {uuid4()}")
    db.add(org)
    db.flush()
    employer = EmployerAccount(org_id=org.id, plan="growth", is_verified=True)
    db.add(employer)
    db.flush()
    db.add(
        EmployerUser(
            employer_account_id=employer.id,
            user_id=employer_id,
            role="recruiter",
            is_active=True,
        )
    )
    job = JobPost(
        source="probe",
        url=f"https://example.com/{uuid4()}",
        title_raw="Data Analyst",
        org_id=org.id,
    )
    db.add(job)
    db.flush()
    shortlist = CandidateShortlist(
        employer_account_id=employer.id,
        created_by_user_id=employer_id,
        job_post_id=job.id,
        name="Probe shortlist",
    )
    db.add(shortlist)
    db.flush()
    db.add(
        CandidateShortlistEntry(
            shortlist_id=shortlist.id,
            candidate_user_id=professional_user,
            overall_score=0.8,
            score_breakdown={},
            explanation={},
            rank=1,
        )
    )
    db.commit()
    db.close()

    _complete_assessment_for(professional_user, db_session_factory, seeded_role_family)
    employer_app = _create_test_app(db_session_factory, employer_id)
    with TestClient(employer_app) as client:
        response = client.get(f"/api/candidates/{professional_user}/verification")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["user_id"] == professional_user
    assert len(payload["assessments"]) == 1


def test_employer_can_read_applicant_not_shortlisted(
    db_session_factory, professional_user, seeded_role_family
):
    employer_id = _create_user(db_session_factory, "employer.applicant@example.com")
    db = db_session_factory()
    org = Organization(name=f"Probe Org {uuid4()}")
    db.add(org)
    db.flush()
    employer = EmployerAccount(org_id=org.id, plan="growth", is_verified=True)
    db.add(employer)
    db.flush()
    db.add(
        EmployerUser(
            employer_account_id=employer.id,
            user_id=employer_id,
            role="recruiter",
            is_active=True,
        )
    )
    job = JobPost(
        source="probe",
        url=f"https://example.com/{uuid4()}",
        title_raw="Data Analyst",
        org_id=org.id,
    )
    db.add(job)
    db.flush()
    db.add(
        JobApplication(
            user_id=professional_user,
            job_post_id=job.id,
            status="applied",
        )
    )
    db.commit()
    db.close()

    _complete_assessment_for(professional_user, db_session_factory, seeded_role_family)
    employer_app = _create_test_app(db_session_factory, employer_id)
    with TestClient(employer_app) as client:
        response = client.get(f"/api/candidates/{professional_user}/verification")

    assert response.status_code == 200, response.text
    assert response.json()["user_id"] == professional_user
