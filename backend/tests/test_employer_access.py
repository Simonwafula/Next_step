"""AUD-06: employers act only on their own postings and on actual applicants."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.employer_routes import router as employer_router
from app.db.database import get_db
from app.db.models import (
    CandidateShortlist,
    EmployerAccount,
    EmployerCandidateRating,
    EmployerUser,
    JobApplication,
    JobPost,
    Organization,
    User,
)
from app.services.auth_service import get_current_user


def _user(db, key):
    user = User(
        uuid=f"uuid-{key}",
        email=f"{key}@test.local",
        hashed_password="x",
        full_name=key,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def world(db_session_factory):
    db = db_session_factory()
    ids = {}
    for key in ("a", "b"):
        org = Organization(name=f"Employer {key.upper()}", verified=True)
        db.add(org)
        db.flush()
        account = EmployerAccount(org_id=org.id, plan="growth", is_verified=True)
        db.add(account)
        db.flush()
        recruiter = _user(db, f"recruiter-{key}")
        db.add(EmployerUser(employer_account_id=account.id, user_id=recruiter.id))
        job = JobPost(
            source="test",
            url=f"https://example.com/{key}",
            org_id=org.id,
            title_raw=f"Analyst {key}",
        )
        db.add(job)
        db.flush()
        ids[f"recruiter_{key}"] = recruiter.id
        ids[f"job_{key}"] = job.id
    applicant = _user(db, "applicant")
    outsider = _user(db, "outsider")
    db.add(JobApplication(user_id=applicant.id, job_post_id=ids["job_a"]))
    ids.update(applicant=applicant.id, outsider=outsider.id)
    db.commit()
    db.close()
    return ids


def _client(db_session_factory, user_id):
    app = FastAPI()
    app.include_router(employer_router)

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_user():
        db = db_session_factory()
        try:
            return db.get(User, user_id)
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_user
    return TestClient(app)


def _count(db_session_factory, model):
    db = db_session_factory()
    try:
        return db.execute(select(func.count()).select_from(model)).scalar_one()
    finally:
        db.close()


def _rating(world, candidate, job_key):
    return {
        "candidate_user_id": world[candidate],
        "job_post_id": world[job_key],
        "sentiment": "yes",
    }


def test_owner_can_score_shortlist_and_rate_applicants(db_session_factory, world):
    client = _client(db_session_factory, world["recruiter_a"])
    scored = client.get(f"/api/employer/jobs/{world['job_a']}/candidates")
    assert scored.status_code == 200
    assert [r["user_id"] for r in scored.json()["results"]] == [world["applicant"]]
    shortlist = client.post(
        f"/api/employer/jobs/{world['job_a']}/shortlist",
        json={"candidate_user_ids": [world["applicant"]]},
    )
    assert shortlist.status_code == 201
    rating = client.post(
        "/api/employer/ratings", json=_rating(world, "applicant", "job_a")
    )
    assert rating.status_code == 201


def test_other_employer_gets_no_candidate_data_and_writes_nothing(
    db_session_factory, world
):
    client = _client(db_session_factory, world["recruiter_b"])
    scored = client.get(f"/api/employer/jobs/{world['job_a']}/candidates")
    assert scored.status_code == 404
    assert "results" not in scored.json()
    shortlist = client.post(
        f"/api/employer/jobs/{world['job_a']}/shortlist",
        json={"candidate_user_ids": [world["applicant"]]},
    )
    assert shortlist.status_code == 404
    rating = client.post(
        "/api/employer/ratings", json=_rating(world, "applicant", "job_a")
    )
    assert rating.status_code == 404
    assert _count(db_session_factory, CandidateShortlist) == 0
    assert _count(db_session_factory, EmployerCandidateRating) == 0


def test_owner_cannot_shortlist_or_rate_nonapplicants(db_session_factory, world):
    client = _client(db_session_factory, world["recruiter_a"])
    shortlist = client.post(
        f"/api/employer/jobs/{world['job_a']}/shortlist",
        json={"candidate_user_ids": [world["applicant"], world["outsider"]]},
    )
    assert shortlist.status_code == 403
    rating = client.post(
        "/api/employer/ratings", json=_rating(world, "outsider", "job_a")
    )
    assert rating.status_code == 403
    assert _count(db_session_factory, CandidateShortlist) == 0
    assert _count(db_session_factory, EmployerCandidateRating) == 0


def test_unknown_job_is_not_found(db_session_factory, world):
    client = _client(db_session_factory, world["recruiter_a"])
    assert client.get("/api/employer/jobs/999999/candidates").status_code == 404
