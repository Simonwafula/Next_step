"""Pesapal API 3.0 checkout, IPN, and callback verification tests."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.payment_routes import router as payment_router
from app.api.user_routes import router as user_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import PaymentOrder, User, UserNotification
from app.services import pesapal_service as pesapal_module
from app.services.auth_service import get_current_user
from app.services.pesapal_service import pesapal_service

IPN_URL = "https://nextstep.test/api/payments/webhooks/pesapal"


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class FakePesapal:
    def __init__(self):
        self.calls = []
        self.token_calls = 0
        self.ipn_registered = False
        self.fail_submit = False
        self.status_by_tracking = {}
        self.merchant_ref_by_tracking = {}

    def client_class(self):
        fake = self

        class _Client:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def request(self, method, url, headers=None, **kwargs):
                fake.calls.append(
                    {
                        "method": method,
                        "url": url,
                        "headers": headers or {},
                        "json": kwargs.get("json"),
                        "params": kwargs.get("params"),
                    }
                )
                return fake.handle(method, url, kwargs)

        return _Client

    def handle(self, method, url, kwargs):
        if url.endswith("/api/Auth/RequestToken"):
            self.token_calls += 1
            expires = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
            return FakeResponse(
                {
                    "token": "pesapal-token",
                    "expiryDate": expires.replace("+00:00", "Z"),
                    "error": None,
                    "status": "200",
                }
            )
        if url.endswith("/api/URLSetup/GetIpnList"):
            if self.ipn_registered:
                return FakeResponse(
                    [
                        {
                            "url": IPN_URL,
                            "ipn_id": "ipn-test-123",
                            "error": None,
                            "status": "200",
                        }
                    ]
                )
            return FakeResponse([])
        if url.endswith("/api/URLSetup/RegisterIPN"):
            self.ipn_registered = True
            return FakeResponse(
                {
                    "url": kwargs.get("json", {}).get("url"),
                    "ipn_id": "ipn-test-123",
                    "ipn_notification_type_description": "POST",
                    "ipn_status": 1,
                    "error": None,
                    "status": "200",
                }
            )
        if url.endswith("/api/Transactions/SubmitOrderRequest"):
            if self.fail_submit:
                return FakeResponse(
                    {
                        "error": {"message": "Merchant unavailable"},
                        "status": "500",
                    },
                    status_code=500,
                )
            payload = kwargs.get("json") or {}
            tracking_id = f"track-{payload.get('id')}"
            self.merchant_ref_by_tracking[tracking_id] = payload.get("id")
            return FakeResponse(
                {
                    "order_tracking_id": tracking_id,
                    "merchant_reference": payload.get("id"),
                    "redirect_url": (
                        "https://cybqa.pesapal.com/pesapaliframe/PesapalIframe3/"
                        f"Index/?OrderTrackingId={tracking_id}"
                    ),
                    "error": None,
                    "status": "200",
                }
            )
        if url.endswith("/api/Transactions/GetTransactionStatus"):
            tracking_id = (kwargs.get("params") or {}).get("orderTrackingId")
            payload = self.status_by_tracking.get(tracking_id)
            if payload is None:
                payload = {
                    "payment_method": "M-Pesa",
                    "amount": 300,
                    "payment_status_description": "Completed",
                    "status_code": 1,
                    "merchant_reference": self.merchant_ref_by_tracking.get(
                        tracking_id, ""
                    ),
                    "currency": "KES",
                    "error": {
                        "error_type": None,
                        "code": None,
                        "message": None,
                    },
                    "status": "200",
                }
            return FakeResponse(payload)
        raise AssertionError(f"Unexpected Pesapal call: {method} {url}")


@pytest.fixture(autouse=True)
def pesapal_config(monkeypatch):
    fake = FakePesapal()
    pesapal_service._reset_cache()
    monkeypatch.setattr(pesapal_module.httpx, "Client", fake.client_class())
    for name, value in {
        "PESAPAL_ENV": "sandbox",
        "PESAPAL_CONSUMER_KEY": "test-key",
        "PESAPAL_CONSUMER_SECRET": "test-secret",
        "PESAPAL_BASE_URL": "",
        "PESAPAL_NOTIFICATION_ID": "",
        "PESAPAL_IPN_URL": IPN_URL,
        "PESAPAL_CALLBACK_URL": "https://nextstep.test/payment-callback.html",
        "PESAPAL_CANCELLATION_URL": (
            "https://nextstep.test/payment-callback.html?status=cancelled"
        ),
        "PESAPAL_IPN_NOTIFICATION_TYPE": "POST",
        "PESAPAL_TIMEOUT_SECONDS": 5,
    }.items():
        monkeypatch.setattr(settings, name, value, raising=False)
    yield fake
    pesapal_service._reset_cache()


def _create_user(factory, email="pesapal.user@example.com") -> int:
    db = factory()
    user = User(
        email=email,
        hashed_password="not-used",
        full_name="Pesapal User",
        subscription_tier="basic",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _make_app(db_session_factory, current_user_id: int) -> FastAPI:
    app = FastAPI()
    app.include_router(user_router, prefix="/api/users")
    app.include_router(payment_router, prefix="/api/payments")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.get(User, current_user_id)
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


def _checkout(client, provider="pesapal", plan_code="professional_monthly"):
    return client.post(
        "/api/users/subscription/checkout",
        json={"plan_code": plan_code, "provider": provider},
    )


def _state(factory, user_id: int, order_ref: str):
    db = factory()
    user = db.get(User, user_id)
    notes = db.execute(
        select(func.count(UserNotification.id)).where(
            UserNotification.user_id == user_id
        )
    ).scalar_one()
    order = db.execute(
        select(PaymentOrder).where(PaymentOrder.order_ref == order_ref)
    ).scalar_one()
    db.expunge(order)
    tier, expires = user.subscription_tier, user.subscription_expires
    db.close()
    return tier, expires, notes, order


def test_pesapal_checkout_persists_order_and_returns_redirect(
    db_session_factory, pesapal_config
):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        response = _checkout(client)

    assert response.status_code == 200, response.text
    payload = response.json()
    order_ref = payload["order_ref"]
    assert payload["provider"] == "pesapal"
    assert payload["status"] == "pending"
    assert payload["checkout_url"].startswith(
        "https://cybqa.pesapal.com/pesapaliframe/"
    )
    assert payload["order_tracking_id"] == f"track-{order_ref}"

    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, expires, notes) == ("basic", None, 0)
    assert (order.provider, order.amount, order.currency, order.status) == (
        "pesapal",
        300,
        "KES",
        "pending",
    )
    assert order.provider_ref == f"track-{order_ref}"

    submit = next(
        call
        for call in pesapal_config.calls
        if call["url"].endswith("/api/Transactions/SubmitOrderRequest")
    )
    body = submit["json"]
    assert body["id"] == order_ref
    assert body["currency"] == "KES"
    assert body["amount"] == 300.0
    assert body["notification_id"] == "ipn-test-123"
    assert body["callback_url"] == "https://nextstep.test/payment-callback.html"
    assert body["billing_address"]["email_address"] == "pesapal.user@example.com"
    assert submit["headers"]["Authorization"] == "Bearer pesapal-token"

    register = next(
        call
        for call in pesapal_config.calls
        if call["url"].endswith("/api/URLSetup/RegisterIPN")
    )
    assert register["json"] == {"url": IPN_URL, "ipn_notification_type": "POST"}

    # A second checkout reuses the cached token and registered IPN id.
    with TestClient(app) as client:
        second = _checkout(client)
    assert second.status_code == 200
    assert pesapal_config.token_calls == 1
    assert (
        len(
            [
                call
                for call in pesapal_config.calls
                if call["url"].endswith("/api/URLSetup/RegisterIPN")
            ]
        )
        == 1
    )


def test_pesapal_checkout_requires_configuration(
    db_session_factory, monkeypatch, pesapal_config
):
    monkeypatch.setattr(settings, "PESAPAL_CONSUMER_KEY", None, raising=False)
    monkeypatch.setattr(settings, "PESAPAL_CONSUMER_SECRET", None, raising=False)
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        response = _checkout(client)

    assert response.status_code == 503
    assert response.json()["detail"] == "Pesapal payments are not configured"
    db = db_session_factory()
    assert db.execute(select(func.count(PaymentOrder.id))).scalar_one() == 0
    db.close()


def test_pesapal_checkout_provider_failure_marks_order_failed(
    db_session_factory, pesapal_config
):
    pesapal_config.fail_submit = True
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        response = _checkout(client)

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Could not start Pesapal checkout. Please try again."
    )
    db = db_session_factory()
    order = db.execute(select(PaymentOrder)).scalar_one()
    assert order.status == "failed"
    assert "Merchant unavailable" in order.failure_reason
    db.close()


def test_pesapal_ipn_completed_grants_plan_once(db_session_factory, pesapal_config):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        body = {
            "OrderNotificationType": "IPNCHANGE",
            "OrderTrackingId": tracking_id,
            "OrderMerchantReference": order_ref,
        }
        first = client.post("/api/payments/webhooks/pesapal", json=body)
        second = client.post("/api/payments/webhooks/pesapal", json=body)

    assert first.status_code == 200
    assert first.json() == {
        "orderNotificationType": "IPNCHANGE",
        "orderTrackingId": tracking_id,
        "orderMerchantReference": order_ref,
        "status": 200,
    }
    assert second.json()["status"] == 200
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert tier == "professional" and expires is not None and notes == 1
    assert order.status == "fulfilled"
    assert order.provider_ref == tracking_id
    assert order.fulfilled_at is not None


def test_pesapal_ipn_get_query_also_processes(db_session_factory):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        response = client.get(
            "/api/payments/webhooks/pesapal",
            params={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == 200
    assert _state(db_session_factory, user_id, order_ref)[0] == "professional"


def test_pesapal_ipn_not_settled_grants_nothing(db_session_factory, pesapal_config):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        pesapal_config.status_by_tracking[tracking_id] = {
            "amount": 300,
            "payment_status_description": "Failed",
            "status_code": 2,
            "merchant_reference": order_ref,
            "currency": "KES",
            "status": "200",
        }
        response = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
    assert response.json()["status"] == 200
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, expires, notes) == ("basic", None, 0)
    assert order.status == "pending"


def test_pesapal_ipn_amount_mismatch_rejects_order(db_session_factory, pesapal_config):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        pesapal_config.status_by_tracking[tracking_id] = {
            "amount": 1,
            "payment_status_description": "Completed",
            "status_code": 1,
            "merchant_reference": order_ref,
            "currency": "KES",
            "status": "200",
        }
        response = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
        # A later correct status cannot revive a rejected order.
        pesapal_config.status_by_tracking.pop(tracking_id)
        retry = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
    assert response.json()["status"] == 200
    assert retry.json()["status"] == 200
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, expires, notes) == ("basic", None, 0)
    assert order.status == "rejected"
    assert "amount mismatch" in order.failure_reason


def test_pesapal_ipn_tracking_id_mismatch_does_not_grant(db_session_factory):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        response = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": "track-someone-else",
                "OrderMerchantReference": order_ref,
            },
        )
    assert response.json()["status"] == 200
    tier, _, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, notes, order.status) == ("basic", 0, "pending")


def test_pesapal_status_merchant_reference_mismatch_rejected(
    db_session_factory, pesapal_config
):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        pesapal_config.status_by_tracking[tracking_id] = {
            "amount": 300,
            "payment_status_description": "Completed",
            "status_code": 1,
            "merchant_reference": "some-other-order",
            "currency": "KES",
            "status": "200",
        }
        response = client.get(
            "/api/payments/pesapal/status",
            params={
                "orderTrackingId": tracking_id,
                "merchantReference": order_ref,
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["reason"] == "merchant reference mismatch"
    tier, _, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, notes, order.status) == ("basic", 0, "pending")


def test_pesapal_status_endpoint_verifies_and_returns_plan(db_session_factory):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        response = client.get(
            "/api/payments/pesapal/status",
            params={
                "orderTrackingId": tracking_id,
                "merchantReference": order_ref,
            },
        )
        duplicate = client.get(
            "/api/payments/pesapal/status",
            params={
                "orderTrackingId": tracking_id,
                "merchantReference": order_ref,
            },
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "processed"
    assert payload["plan_code"] == "professional_monthly"
    assert payload["order_status"] == "fulfilled"
    assert payload["payment_status"] == "Completed"
    assert duplicate.json()["status"] == "duplicate"
    assert duplicate.json()["order_status"] == "fulfilled"
    tier, expires, notes, order = _state(db_session_factory, user_id, order_ref)
    assert tier == "professional" and expires is not None and notes == 1
    assert order.status == "fulfilled"


def test_pesapal_status_requires_reference(db_session_factory):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        response = client.get("/api/payments/pesapal/status")
    assert response.status_code == 400


def test_pesapal_ipn_unknown_order_is_acknowledged(db_session_factory):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        response = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": "track-unknown",
                "OrderMerchantReference": "missing-order",
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == 200


def test_pesapal_pending_payment_status_is_not_an_error(
    db_session_factory, pesapal_config
):
    """Pesapal reports pending orders as status 500/payment_details_not_found."""
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        pesapal_config.status_by_tracking[tracking_id] = {
            "payment_method": "",
            "amount": 300.0,
            "payment_status_description": "INVALID",
            "status_code": 0,
            "merchant_reference": order_ref,
            "currency": "KES",
            "error": {
                "error_type": "api_error",
                "code": "payment_details_not_found",
                "message": "Pending Payment",
            },
            "status": "500",
        }
        ipn = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
        status = client.get(
            "/api/payments/pesapal/status",
            params={
                "orderTrackingId": tracking_id,
                "merchantReference": order_ref,
            },
        )
    assert ipn.json()["status"] == 200
    assert status.status_code == 200
    assert status.json()["status"] == "not_settled"
    assert status.json()["payment_status"] == "INVALID"
    tier, _, notes, order = _state(db_session_factory, user_id, order_ref)
    assert (tier, notes, order.status) == ("basic", 0, "pending")


def test_frontend_uses_pesapal_and_has_callback_page():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "frontend"
    for script in ("career-pathways.js", "skills-gap-scan.js"):
        text = (root / "js" / script).read_text()
        assert "provider = 'pesapal'" in text
    callback = (root / "payment-callback.html").read_text()
    assert "/payments/pesapal/status" in callback
    assert "OrderTrackingId" in callback
    assert "OrderMerchantReference" in callback


def test_pesapal_status_lookup_error_returns_500_to_pesapal(
    db_session_factory, pesapal_config
):
    user_id = _create_user(db_session_factory)
    app = _make_app(db_session_factory, user_id)
    with TestClient(app) as client:
        order_ref = _checkout(client).json()["order_ref"]
        tracking_id = f"track-{order_ref}"
        pesapal_config.status_by_tracking[tracking_id] = {
            "error": {"message": "Temporary upstream error"},
            "status": "500",
        }
        response = client.post(
            "/api/payments/webhooks/pesapal",
            json={
                "OrderNotificationType": "IPNCHANGE",
                "OrderTrackingId": tracking_id,
                "OrderMerchantReference": order_ref,
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == 500
    assert _state(db_session_factory, user_id, order_ref)[0] == "basic"


def test_paid_requires_consistent_completion_fields():
    from app.api.payment_routes import _pesapal_paid

    assert not _pesapal_paid({"payment_status_description": "Failed", "status_code": 1})
    assert not _pesapal_paid(
        {"payment_status_description": "Completed", "status_code": 2}
    )
