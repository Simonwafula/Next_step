"""AUD-08: paid access only from a verified, settled, matching order."""

import hashlib
import hmac
import json
import threading
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.api.payment_routes import router as payment_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Base, PaymentOrder, User, UserNotification
from app.services.subscription_service import subscription_service

STRIPE_SECRET = "stripe-test-secret"
MPESA_SECRET = "mpesa-test-secret"


@pytest.fixture(autouse=True)
def _webhook_secrets(monkeypatch):
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", STRIPE_SECRET)
    monkeypatch.setattr(settings, "MPESA_WEBHOOK_SECRET", MPESA_SECRET)


@pytest.fixture()
def client(db_session_factory):
    app = FastAPI()
    app.include_router(payment_router, prefix="/api/payments")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def _create_user(factory, email: str = "webhook.user@example.com") -> int:
    db = factory()
    user = User(
        email=email,
        hashed_password="not-used",
        full_name="Webhook User",
        subscription_tier="basic",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _create_order(
    factory, user_id: int, provider: str, plan_code: str = "professional_monthly"
) -> str:
    db = factory()
    user = db.get(User, user_id)
    order_ref = subscription_service.create_checkout(db, user, plan_code, provider)[
        "order_ref"
    ]
    db.close()
    return order_ref


def _sign(secret: str, payload: bytes) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


def _stripe_event(order_ref, user_id, **overrides) -> dict:
    session = {
        "id": f"cs_test_{order_ref}",
        "client_reference_id": order_ref,
        "payment_status": "paid",
        "amount_total": 30000,
        "currency": "kes",
        "metadata": {"user_id": str(user_id), "plan_code": "professional_monthly"},
    }
    session.update(overrides)
    return {"type": "checkout.session.completed", "data": {"object": session}}


def _mpesa_event(order_ref, user_id, **overrides) -> dict:
    event = {
        "status": "SUCCESS",
        "amount": 300,
        "currency": "KES",
        "receipt": f"RCPT{order_ref[:8].upper()}",
        "reference": {
            "order_ref": order_ref,
            "user_id": user_id,
            "plan_code": "professional_monthly",
        },
    }
    event.update(overrides)
    return event


def _post_stripe(client, body: dict):
    payload = json.dumps(body).encode()
    timestamp = int(time.time())
    mac = hmac.new(
        STRIPE_SECRET.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return client.post(
        "/api/payments/webhooks/stripe",
        content=payload,
        headers={"Stripe-Signature": f"t={timestamp},v1={mac}"},
    )


def _post_mpesa(client, body: dict):
    payload = json.dumps(body).encode()
    return client.post(
        "/api/payments/webhooks/mpesa",
        content=payload,
        headers={"X-Mpesa-Signature": _sign(MPESA_SECRET, payload)},
    )


def _state(factory, user_id: int, order_ref: str | None = None):
    db = factory()
    user = db.get(User, user_id)
    notes = db.execute(
        select(func.count(UserNotification.id)).where(
            UserNotification.user_id == user_id
        )
    ).scalar_one()
    order = None
    if order_ref:
        order = db.execute(
            select(PaymentOrder).where(PaymentOrder.order_ref == order_ref)
        ).scalar_one()
        db.expunge(order)
    tier, expires = user.subscription_tier, user.subscription_expires
    db.close()
    return tier, expires, notes, order


def test_stripe_webhook_rejects_missing_signature(client):
    resp = client.post(
        "/api/payments/webhooks/stripe",
        json={"type": "checkout.session.completed", "data": {"object": {}}},
    )
    assert resp.status_code == 403


def test_checkout_persists_pending_order(db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "stripe")
    _, _, _, order = _state(db_session_factory, user_id, order_ref)
    assert (order.user_id, order.plan_code, order.provider) == (
        user_id,
        "professional_monthly",
        "stripe",
    )
    assert (order.amount, order.currency, order.status) == (300, "KES", "pending")


def test_stripe_settled_order_grants_plan(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "stripe")

    resp = _post_stripe(client, _stripe_event(order_ref, user_id))

    assert resp.status_code == 200
    assert resp.json()["status"] == "processed"
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert tier == "professional" and expires is not None and notes == 1
    assert order.status == "fulfilled"
    assert order.provider_ref == f"cs_test_{order_ref}"
    assert order.fulfilled_at is not None


def test_mpesa_settled_order_grants_plan(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "mpesa")

    resp = _post_mpesa(client, _mpesa_event(order_ref, user_id))

    assert resp.status_code == 200
    assert resp.json()["status"] == "processed"
    tier, _, notes, order = _state(db_session_factory, user_id, order_ref)
    assert tier == "professional" and notes == 1
    assert order.status == "fulfilled"


@pytest.mark.parametrize(
    "provider, overrides",
    [
        ("stripe", {"payment_status": "unpaid"}),
        ("mpesa", {"status": "FAILED"}),
    ],
)
def test_unpaid_order_grants_nothing(client, db_session_factory, provider, overrides):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, provider)
    if provider == "stripe":
        resp = _post_stripe(client, _stripe_event(order_ref, user_id, **overrides))
    else:
        resp = _post_mpesa(client, _mpesa_event(order_ref, user_id, **overrides))

    assert resp.json()["status"] == "not_settled"
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, expires, notes) == ("basic", None, 0)
    assert order.status == "pending"


@pytest.mark.parametrize(
    "overrides, reason",
    [
        ({"amount_total": 100}, "amount mismatch"),
        ({"amount_total": 30050}, "amount mismatch"),
        ({"amount_total": None}, "amount mismatch"),
        ({"currency": "usd"}, "currency mismatch"),
        (
            {"metadata": {"user_id": "999999", "plan_code": "professional_monthly"}},
            "user mismatch",
        ),
        (
            {"metadata": {"plan_code": "enterprise_monthly"}},
            "plan mismatch",
        ),
        ({"id": None}, "missing provider reference"),
    ],
)
def test_settlement_mismatch_rejects_order(
    client, db_session_factory, overrides, reason
):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "stripe")

    resp = _post_stripe(client, _stripe_event(order_ref, user_id, **overrides))

    body = resp.json()
    assert body["status"] == "rejected" and reason in body["reason"]
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, expires, notes) == ("basic", None, 0)
    assert order.status == "rejected" and reason in order.failure_reason

    # A later, correct notification cannot revive a rejected order.
    retry = _post_stripe(client, _stripe_event(order_ref, user_id))
    assert retry.json()["status"] == "duplicate"
    assert _state(db_session_factory, user_id)[0] == "basic"


def test_mpesa_amount_mismatch_rejects_order(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "mpesa")

    resp = _post_mpesa(client, _mpesa_event(order_ref, user_id, amount=1))

    assert resp.json()["status"] == "rejected"
    assert _state(db_session_factory, user_id)[0] == "basic"


def test_enterprise_price_cannot_be_paid_with_professional_amount(
    client, db_session_factory
):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(
        db_session_factory, user_id, "stripe", plan_code="enterprise_monthly"
    )
    event = _stripe_event(
        order_ref,
        user_id,
        metadata={"user_id": str(user_id), "plan_code": "enterprise_monthly"},
    )

    resp = _post_stripe(client, event)

    assert resp.json()["status"] == "rejected"
    assert _state(db_session_factory, user_id)[0] == "basic"


def test_forged_payload_without_order_grants_nothing(client, db_session_factory):
    """The pre-AUD-08 shape (user_id + plan_code only) no longer grants."""
    user_id = _create_user(db_session_factory)
    stripe_body = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "metadata": {
                    "user_id": str(user_id),
                    "plan_code": "enterprise_monthly",
                }
            }
        },
    }
    mpesa_body = {
        "status": "SUCCESS",
        "reference": {"user_id": user_id, "plan_code": "enterprise_monthly"},
    }

    assert _post_stripe(client, stripe_body).json()["status"] == "unknown_order"
    assert _post_mpesa(client, mpesa_body).json()["status"] == "unknown_order"
    tier, expires, notes, _ = _state(db_session_factory, user_id)
    assert (tier, expires, notes) == ("basic", None, 0)


def test_order_for_other_provider_is_unknown(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "stripe")

    resp = _post_mpesa(client, _mpesa_event(order_ref, user_id))

    assert resp.json()["status"] == "unknown_order"
    _, _, _, order = _state(db_session_factory, user_id, order_ref)
    assert order.status == "pending"


def test_duplicate_notification_grants_once(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    order_ref = _create_order(db_session_factory, user_id, "stripe")
    event = _stripe_event(order_ref, user_id)

    assert _post_stripe(client, event).json()["status"] == "processed"
    _, first_expiry, _, _ = _state(db_session_factory, user_id)
    second = _post_stripe(client, event)

    assert second.status_code == 200
    assert second.json()["status"] == "duplicate"
    tier, expires, notes, _ = _state(db_session_factory, user_id)
    assert tier == "professional" and expires == first_expiry and notes == 1


def test_provider_reference_cannot_settle_two_orders(client, db_session_factory):
    user_id = _create_user(db_session_factory)
    first = _create_order(db_session_factory, user_id, "mpesa")
    second = _create_order(db_session_factory, user_id, "mpesa")

    ok = _post_mpesa(client, _mpesa_event(first, user_id, receipt="RCPTSAME"))
    replay = _post_mpesa(client, _mpesa_event(second, user_id, receipt="RCPTSAME"))

    assert ok.json()["status"] == "processed"
    assert replay.json()["status"] == "rejected"
    assert replay.json()["reason"] == "provider reference already used"
    _, _, notes, order = _state(db_session_factory, user_id, second)
    assert notes == 1 and order.status == "pending"


def test_concurrent_delivery_grants_once(tmp_path):
    """Several workers deliver the same settlement at once: one grant."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'orders.sqlite'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    user_id = _create_user(factory)
    order_ref = _create_order(factory, user_id, "stripe")

    workers = 6
    barrier = threading.Barrier(workers)
    results: list[str] = []
    errors: list[BaseException] = []

    def deliver():
        db = factory()
        try:
            barrier.wait()
            outcome = subscription_service.fulfil_order(
                db,
                provider="stripe",
                order_ref=order_ref,
                provider_ref=f"cs_test_{order_ref}",
                paid=True,
                amount=300,
                currency="kes",
            )
            results.append(outcome["status"])
        except BaseException as exc:  # surfaced below
            errors.append(exc)
        finally:
            db.close()

    threads = [threading.Thread(target=deliver) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert sorted(results) == ["duplicate"] * (workers - 1) + ["processed"]
    tier, _, notes, order = _state(factory, user_id, order_ref)
    assert tier == "professional" and notes == 1 and order.status == "fulfilled"
    engine.dispose()
