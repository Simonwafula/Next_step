"""Manual seeker erasure. Only the operator CLI invokes this service."""

import secrets
from datetime import datetime
from uuid import uuid4

from sqlalchemy import delete, func, inspect, select, update
from sqlalchemy.orm import Session

from ..db import models as m
from .auth_service import auth_service, is_admin_user


class ReviewRequired(ValueError):
    """The operator must resolve a conflict or review the current request."""


def _review(db: Session, user_id: int) -> tuple[m.User, m.AccountDeletionRequest]:
    user = db.scalar(
        select(m.User)
        .where(m.User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    request = db.scalar(
        select(m.AccountDeletionRequest)
        .where(m.AccountDeletionRequest.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not user or not request or not user.is_active or not user.is_verified:
        raise ReviewRequired("No current request from an active verified account.")
    if is_admin_user(user) or any(
        db.scalar(select(model.id).where(field == user_id).limit(1)) is not None
        for model, field in (
            (m.EmployerUser, m.EmployerUser.user_id),
            (m.EmployerCandidateRating, m.EmployerCandidateRating.rated_by_user_id),
            (m.CandidateShortlist, m.CandidateShortlist.created_by_user_id),
        )
    ):
        raise ReviewRequired(
            "Resolve administrator or employer responsibilities first."
        )
    unresolved = db.scalar(
        select(m.PaymentOrder.id)
        .where(
            m.PaymentOrder.user_id == user_id,
            m.PaymentOrder.status.not_in(("fulfilled", "failed", "rejected")),
        )
        .limit(1)
    )
    if unresolved is not None:
        raise ReviewRequired("Reconcile pending orders before erasure.")
    return user, request


def _seeker_records(db: Session, user: m.User):
    """Children precede parents. Beta membership follows the verified email."""
    uid = user.id
    # The beta tables predate Alembic and may be absent on fresh installs.
    schema = inspect(db.connection())
    signups = schema.has_table(m.BetaSignup.__tablename__)
    if signups != schema.has_table(m.BetaActivity.__tablename__):
        raise ReviewRequired("Reconcile the incomplete beta schema before erasure.")
    if signups:
        email = func.lower(m.BetaSignup.email) == user.email.lower()
        beta = select(m.BetaSignup.id).where(email)
        yield m.BetaActivity, m.BetaActivity.beta_id.in_(beta)
        yield m.BetaSignup, email
    for child, key, parent in (
        (m.JobAlertDelivery, m.JobAlertDelivery.alert_id, m.JobAlert),
        (
            m.VerificationProvenance,
            m.VerificationProvenance.evidence_id,
            m.CandidateEvidence,
        ),
        (
            m.AssessmentSessionAnswer,
            m.AssessmentSessionAnswer.session_id,
            m.AssessmentSession,
        ),
    ):
        yield child, key.in_(select(parent.id).where(parent.user_id == uid))
    for model in (m.EmployerCandidateRating, m.CandidateShortlistEntry):
        yield model, model.candidate_user_id == uid
    for model in (
        m.InterviewPreparation,
        m.ApplicationFunnelEvent,
        m.JobApplication,
        m.SavedJob,
        m.JobAlert,
        m.UserNotification,
        m.SearchHistory,
        m.SearchServingLog,
        m.UserAnalytics,
        m.UserJobRecommendation,
        m.CompanyReview,
        m.SkillAssessment,
        m.CandidateEvidence,
        m.AssessmentSession,
        m.UserProfile,
    ):
        yield model, model.user_id == uid
    yield (
        m.PaymentOrder,
        (m.PaymentOrder.user_id == uid) & (m.PaymentOrder.status != "fulfilled"),
    )


def review_erasure(db: Session, user_id: int, *, approve: str | None = None) -> dict:
    """Preview by default. Caller owns the transaction and must commit on success."""
    user, request = _review(db, user_id)
    # Bind a decision to this request, never to a recycled numeric user ID alone.
    stamp = request.requested_at.isoformat(timespec="microseconds") + "Z"
    if approve is not None and approve != stamp:
        raise ReviewRequired("Request has changed. Review the current request again.")
    report = {
        "user_id": user_id,
        "requested_at": stamp,
        "account_uuid": user.uuid,
        "counts": {},
        "applied": False,
    }
    for model, entries in _seeker_records(db, user):
        if approve is None:
            count = db.scalar(select(func.count()).select_from(model).where(entries))
        else:
            count = db.execute(
                delete(model)
                .where(entries)
                .execution_options(synchronize_session=False)
            ).rowcount
        if count:
            report["counts"][model.__tablename__] = count
    if approve is None:
        return report
    for model, column in (
        (m.JobDedupeMap, m.JobDedupeMap.reviewed_by),
        (m.CompanyReview, m.CompanyReview.moderated_by),
    ):
        db.execute(update(model).where(column == user_id).values({column: None}))
    db.execute(
        update(m.PaymentOrder)
        .where(m.PaymentOrder.user_id == user_id)
        .values(failure_reason=None, updated_at=m.PaymentOrder.updated_at)
    )
    # Never recycle the account ID referenced by financial rows and old sessions.
    user.uuid = str(uuid4())
    user.email = f"removed-{user.uuid}@example.invalid"
    user.full_name = "Deleted account"
    user.hashed_password = auth_service.get_password_hash(secrets.token_urlsafe(32))
    user.phone = user.whatsapp_number = user.last_login = user.subscription_expires = (
        None
    )
    user.subscription_tier = "basic"
    user.is_verified = user.is_active = False
    user.token_version += 1
    user.created_at = datetime.utcnow()
    removed = db.execute(
        delete(m.AccountDeletionRequest).where(
            m.AccountDeletionRequest.user_id == user_id,
            m.AccountDeletionRequest.requested_at == request.requested_at,
        )
    ).rowcount
    if removed != 1:
        raise ReviewRequired("Request withdrawn. Roll back erasure.")
    db.flush()
    report["applied"] = True
    return report


def reapply_on_restore(db: Session, receipt: dict) -> dict:
    """Offline restore only. Operator must authenticate the external approval log."""
    uid = receipt.get("user_id")
    if receipt.get("applied") is not True or type(uid) is not int:
        raise ReviewRequired("Use a completed approval receipt.")
    user = db.scalar(select(m.User).where(m.User.id == uid).with_for_update())
    if not user or not user.uuid or user.uuid != receipt.get("account_uuid"):
        raise ReviewRequired("Account identity differs. Reconcile the restore offline.")
    stamp = receipt.get("requested_at")
    try:
        requested_at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%fZ")
    except (TypeError, ValueError) as exc:
        raise ReviewRequired("Invalid approval timestamp.") from exc
    with db.begin_nested():
        if not db.get(m.AccountDeletionRequest, uid):
            db.add(m.AccountDeletionRequest(user_id=uid, requested_at=requested_at))
            db.flush()
        return review_erasure(db, uid, approve=stamp)
