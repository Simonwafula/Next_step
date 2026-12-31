"""PLAN-4.1 manual review, retention, and transaction safety."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from typer.testing import CliRunner

import cli
from app.db import models as m
from app.services.account_erasure import review_erasure, ReviewRequired


@pytest.fixture()
def requested(db_session_factory):
    with db_session_factory() as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        for i in (1, 2):
            db.add(
                m.User(
                    id=i,
                    email=f"seeker{i}@example.org",
                    hashed_password="unused",
                    full_name="Synthetic Seeker",
                    is_verified=True,
                    phone="0712345678",
                )
            )
        db.add(
            m.JobPost(
                id=1,
                title_raw="Analyst",
                source="fixture",
                url="https://example.org/job",
            )
        )
        db.flush()
        for i in (1, 2):
            db.add(m.UserProfile(user_id=i, cv_data={"notes": "private"}))
            db.add(m.SavedJob(user_id=i, job_post_id=1))
            db.add(m.JobAlert(user_id=i, name="News", query="analyst"))
            db.add(m.JobApplication(user_id=i, job_post_id=1, cover_letter="private"))
            db.add(
                m.BetaSignup(
                    id=i,
                    full_name="Person",
                    email=f"SEEKER{i}@example.org",
                    phone="test",
                    university="A",
                    year_of_study="1",
                    field_of_study="B",
                    skills="C",
                    career_goals="D",
                )
            )
        db.flush()
        db.add(m.BetaActivity(beta_id=1, event_type="login"))
        db.add(m.AccountDeletionRequest(user_id=1))
        for status in ["fulfilled", "failed"]:
            db.add(
                m.PaymentOrder(
                    user_id=1,
                    plan_code="professional_monthly",
                    provider="paystack",
                    amount=300,
                    currency="KES",
                    status=status,
                    failure_reason="private",
                )
            )
        db.commit()
        return review_erasure(db, 1)


def test_manual_review_and_scope(db_session_factory, requested, monkeypatch):
    monkeypatch.setattr(cli, "SessionLocal", db_session_factory)
    runner = CliRunner()
    args = ["review-deletion", "1"]
    assert runner.invoke(cli.app, args).exit_code == 0
    assert runner.invoke(cli.app, args + ["--approve-request", "wrong"]).exit_code == 1
    with db_session_factory() as db:
        assert db.get(m.User, 1).is_active
        assert db.query(m.UserProfile).count() == 2
    result = runner.invoke(
        cli.app, args + ["--approve-request", requested["requested_at"]]
    )
    assert result.exit_code == 0, result.output
    assert "seeker1@" not in result.output
    assert runner.invoke(cli.app, args).exit_code == 1
    with db_session_factory() as db:
        user = db.get(m.User, 1)
        assert not user.is_active and not user.is_verified and not user.phone
        assert user.token_version == 1 and user.uuid != requested["account_uuid"]
        assert user.email.endswith("@example.invalid")
        assert db.get(m.User, 2).is_active
        assert db.get(m.AccountDeletionRequest, 1) is None
        for model in (m.SavedJob, m.JobAlert, m.JobApplication, m.UserProfile):
            assert db.query(model).one().user_id == 2
        assert db.query(m.BetaSignup).one().id == 2
        assert not db.query(m.BetaActivity).count()
        order = db.query(m.PaymentOrder).one()
        assert (
            order.status == "fulfilled"
            and order.failure_reason is None
            and order.amount == 300
        )
        assert db.get(m.JobPost, 1).is_active


def test_withdrawn_and_resubmitted_request_requires_new_review(
    db_session_factory, requested
):
    with db_session_factory() as db:
        db.delete(db.get(m.AccountDeletionRequest, 1))
        db.commit()
        with pytest.raises(ReviewRequired):
            review_erasure(db, 1, approve=requested["requested_at"])
        db.add(
            m.AccountDeletionRequest(
                user_id=1, requested_at=datetime.utcnow() + timedelta(seconds=3)
            )
        )
        db.commit()
        with pytest.raises(ReviewRequired):
            review_erasure(db, 1, approve=requested["requested_at"])
        assert db.get(m.User, 1).is_active


def test_unsettled_order_refusal_and_rollback(db_session_factory, requested):
    with db_session_factory() as db:
        db.query(m.PaymentOrder).filter_by(status="failed").update(
            {"status": "pending"}
        )
        db.commit()
        with pytest.raises(ReviewRequired):
            review_erasure(db, 1, approve=requested["requested_at"])
        db.query(m.PaymentOrder).filter_by(status="pending").update(
            {"status": "failed"}
        )
        db.commit()
        review_erasure(db, 1, approve=requested["requested_at"])
        db.rollback()
        assert db.get(m.User, 1).is_active and db.get(m.AccountDeletionRequest, 1)
        assert (
            db.query(m.JobAlert).count() == 2 and db.query(m.PaymentOrder).count() == 2
        )


def test_restore_before_request_requires_matching_completed_receipt(
    db_session_factory, requested
):
    from app.services.account_erasure import reapply_on_restore

    with db_session_factory() as db:
        receipt = review_erasure(db, 1, approve=requested["requested_at"])
        db.rollback()
        db.delete(db.get(m.AccountDeletionRequest, 1))
        db.commit()
        for wrong in [
            requested,
            dict(receipt, user_id=2),
            dict(receipt, requested_at="bad"),
        ]:
            with pytest.raises(ReviewRequired):
                reapply_on_restore(db, wrong)
        assert not db.query(m.AccountDeletionRequest).count()
        assert reapply_on_restore(db, receipt)["applied"]
        db.commit()
        with pytest.raises(ReviewRequired):
            reapply_on_restore(db, receipt)
        assert db.get(m.User, 2).is_active
        assert db.query(m.UserProfile).one().user_id == 2
        assert db.query(m.PaymentOrder).one().status == "fulfilled"


def test_legacy_beta_schema_must_be_complete_or_absent(db_session_factory, requested):
    with db_session_factory() as db:
        assert db.get_bind().dialect.name == "sqlite"
        m.BetaActivity.__table__.drop(db.connection())
        with pytest.raises(ReviewRequired, match="incomplete beta"):
            review_erasure(db, 1, approve=requested["requested_at"])
        assert db.get(m.User, 1).is_active
        m.BetaSignup.__table__.drop(db.connection())
        assert review_erasure(db, 1, approve=requested["requested_at"])["applied"]
        db.rollback()
