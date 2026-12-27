"""AUD-08: paid access only from a verified, settled, matching order."""

import hashlib
import hmac
import json
import threading
import time

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.api.payment_routes import router as payment_router
from app.core.config import settings
from app.services.auth_service import get_current_user
from app.services import paystack_service as paystack
from app.db.database import get_db
from app.db.models import Base, PaymentOrder, User, UserNotification
from app.services.subscription_service import subscription_service

SECRET = "sk_test_synthetic"
HOOK = "/api/payments/webhooks/paystack"
STATUS = "/api/payments/paystack/status"


@pytest.fixture(autouse=True)
def gateway(monkeypatch):
    monkeypatch.setattr(settings, "PAYSTACK_SECRET_KEY", SECRET)
    monkeypatch.setattr(settings, "PAYSTACK_WEBHOOK_SECRET", "")
    monkeypatch.setattr(settings, "APP_ENV", "dev")
    requests = []

    def request(method, url, **kw):
        requests.append((method, url, kw))
        assert method == "POST"
        return httpx.Response(
            200,
            request=httpx.Request(method, url),
            json={
                "status": True,
                "data": {
                    "reference": kw["json"]["reference"],
                    "authorization_url": "https://checkout.paystack.com/abc123",
                },
            },
        )

    monkeypatch.setattr(paystack.httpx, "request", request)
    return requests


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


def test_concurrent_delivery_grants_once(tmp_path):
    """Several workers deliver the same settlement at once: one grant."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'orders.sqlite'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    user_id = _create_user(factory)
    order_ref = _create_order(factory, user_id, "paystack")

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
                provider="paystack",
                order_ref=order_ref,
                provider_ref="123",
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


def charge(ref, uid, **changes):
    data = {
        "reference": ref,
        "status": "success",
        "domain": "test",
        "amount": 30000,
        "currency": "KES",
        "id": 123,
        "metadata": {"user_id": str(uid), "plan_code": "professional_monthly"},
    }
    return {**data, **changes}


def post(client, data, event="charge.success"):
    body = json.dumps({"event": event, "data": data}, indent=1).encode()
    return client.post(
        HOOK,
        content=body,
        headers={
            "x-paystack-signature": hmac.new(
                SECRET.encode(), body, hashlib.sha512
            ).hexdigest()
        },
    )


@pytest.fixture
def order(db_session_factory):
    uid = _create_user(db_session_factory)
    return uid, _create_order(db_session_factory, uid, "paystack")


def login(client, uid):
    client.app.dependency_overrides[get_current_user] = lambda: User(id=uid)


def test_initialize(order, gateway, db_session_factory):
    uid, ref = order
    method, url, options = gateway[0]
    assert (method, url) == ("POST", "https://api.paystack.co/transaction/initialize")
    assert options["headers"]["Authorization"] == "Bearer " + SECRET
    data = options["json"]
    assert data["reference"] == ref
    assert data["amount"] == "30000" and data["currency"] == "KES"
    assert data["channels"] == ["mobile_money", "card"]
    assert data["email"] == "webhook.user@example.com"
    assert json.loads(data["metadata"]) == {
        "user_id": str(uid),
        "plan_code": "professional_monthly",
        "cancel_action": data["callback_url"] + "?status=cancelled&reference=" + ref,
    }
    stored = _state(db_session_factory, uid, ref)[3]
    assert (
        stored.status,
        stored.provider,
        stored.user_id,
        stored.amount,
        stored.currency,
    ) == ("pending", "paystack", uid, 300, "KES")


@pytest.mark.parametrize(
    "failure", ["http", "timeout", "untrusted", "reference", "error", "invalid"]
)
def test_initialization_failure(monkeypatch, db_session_factory, failure):
    uid = _create_user(db_session_factory)

    def bad(method, url, **kw):
        if failure == "timeout":
            raise httpx.ReadTimeout("timeout")
        ref = kw["json"]["reference"]
        payload = {
            "status": failure != "error",
            "data": {
                "reference": "wrong" if failure == "reference" else ref,
                "authorization_url": "https://checkout.paystack.com.example.org/foo"
                if failure == "untrusted"
                else "https://checkout.paystack.com/foo",
            },
        }
        return httpx.Response(
            503 if failure == "http" else 200,
            request=httpx.Request(method, url),
            json=[] if failure == "invalid" else payload,
        )

    monkeypatch.setattr(paystack.httpx, "request", bad)
    from fastapi import HTTPException

    with db_session_factory() as db:
        with pytest.raises(HTTPException) as err:
            subscription_service.create_checkout(
                db, db.get(User, uid), "professional_monthly", "paystack"
            )
        assert err.value.status_code == 502
        assert db.scalar(select(PaymentOrder)).status == "failed"


@pytest.mark.parametrize(
    ("env", "key"), [("dev", ""), ("prod", SECRET), ("production", SECRET)]
)
def test_disabled_checkout(db_session_factory, monkeypatch, env, key):
    from fastapi import HTTPException

    uid = _create_user(db_session_factory)
    monkeypatch.setattr(settings, "APP_ENV", env)
    monkeypatch.setattr(settings, "PAYSTACK_SECRET_KEY", key)
    with db_session_factory() as db:
        with pytest.raises(HTTPException) as err:
            subscription_service.create_checkout(
                db, db.get(User, uid), "professional_monthly", "paystack"
            )
        assert err.value.status_code == 503
        assert db.scalar(select(PaymentOrder)) is None


@pytest.mark.parametrize("age", [0, 301, -301])
def test_timestamp_signature(order, client, monkeypatch, age):
    uid, ref = order
    secret = "whsec_synthetic"
    monkeypatch.setattr(settings, "PAYSTACK_WEBHOOK_SECRET", secret)
    monkeypatch.setattr(time, "time", lambda: 1800000000)
    body = json.dumps({"event": "charge.success", "data": charge(ref, uid)}).encode()
    stamp = str(int(time.time()) - age)
    digest = hmac.new(
        secret.encode(), stamp.encode() + b"." + body, hashlib.sha512
    ).hexdigest()
    headers = {"Paystack-Signature": f"t={stamp},v1=whk_old:bad,v1=whk_new:{digest}"}
    assert post(client, charge(ref, uid)).status_code == 401
    assert client.post(HOOK, content=body + b" ", headers=headers).status_code == 401
    res = client.post(HOOK, content=body, headers=headers)
    assert res.status_code == (401 if age else 200)
    if not age:
        assert res.json()["status"] == "processed"


def test_unsigned_or_unknown_event(client, order, db_session_factory):
    uid, ref = order
    for signature in ("", "bad"):
        assert (
            client.post(
                HOOK,
                json={"event": "charge.success", "data": charge(ref, uid)},
                headers={"x-paystack-signature": signature},
            ).status_code
            == 401
        )
    assert (
        post(client, charge(ref, uid), "transfer.success").json()["status"] == "ignored"
    )
    assert post(client, charge("a" * 32, uid)).json()["status"] == "unknown_order"
    assert _state(db_session_factory, uid)[:3] == ("basic", None, 0)


@pytest.mark.parametrize(
    "change",
    [
        {"amount": 30050},
        {"amount": 30000.0},
        {"amount": 1},
        {"amount": None},
        {"currency": "USD"},
        {"id": None},
        {"id": True},
        {"metadata": {}},
        {"metadata": {"user_id": "99", "plan_code": "professional_monthly"}},
        {"metadata": {"user_id": "1", "plan_code": "enterprise_monthly"}},
    ],
)
def test_mismatch_cannot_be_revived(order, client, db_session_factory, change):
    uid, ref = order
    assert post(client, charge(ref, uid, **change)).json()["status"] == "rejected"
    assert post(client, charge(ref, uid)).json()["status"] == "duplicate"
    tier, expiry, count, stored = _state(db_session_factory, uid, ref)
    assert (tier, expiry, count, stored.status) == ("basic", None, 0, "rejected")


def test_enterprise_price(client, db_session_factory, gateway):
    uid = _create_user(db_session_factory)
    ref = _create_order(db_session_factory, uid, "paystack", "enterprise_monthly")
    assert gateway[0][2]["json"]["amount"] == "500000"
    assert (
        post(
            client,
            charge(
                ref,
                uid,
                metadata={"user_id": str(uid), "plan_code": "enterprise_monthly"},
            ),
        ).json()["status"]
        == "rejected"
    )
    assert _state(db_session_factory, uid)[0] == "basic"


def test_duplicate_charge_once(order, client, db_session_factory):
    uid, ref = order
    assert (
        post(client, charge(ref, uid, domain="live")).json()["status"] == "not_settled"
    )
    assert (
        post(client, charge(ref, uid, status="pending")).json()["status"]
        == "not_settled"
    )
    assert post(client, charge(ref, uid)).json()["status"] == "processed"
    tier, expiry, count, stored = _state(db_session_factory, uid, ref)
    assert tier == "professional" and expiry and count == 1
    assert stored.status == "fulfilled" and stored.provider_ref == "123"
    assert post(client, charge(ref, uid)).json()["status"] == "duplicate"
    other = _create_order(db_session_factory, uid, "paystack")
    assert post(client, charge(other, uid)).json()["status"] == "rejected"
    assert _state(db_session_factory, uid)[:3] == (tier, expiry, 1)
    login(client, uid)
    assert client.get(STATUS, params={"reference": ref}).json() == {
        "status": "fulfilled"
    }


def test_only_owner_can_verify(client, order, db_session_factory, gateway):
    uid, ref = order
    assert client.get(STATUS, params={"reference": ref}).status_code == 401
    login(client, _create_user(db_session_factory, "other@example.com"))
    assert client.get(STATUS, params={"reference": ref}).status_code == 404
    assert len(gateway) == 1
    assert _state(db_session_factory, uid)[:3] == ("basic", None, 0)


@pytest.mark.parametrize(
    "initial",
    ["pending", "abandoned", "failed", "wrong_reference", "timeout", "domain"],
)
def test_status_retry_and_webhook(
    client, db_session_factory, order, monkeypatch, initial
):
    uid, ref = order
    login(client, uid)
    data = charge(ref, uid)
    attempts = [initial, "success"]

    def verify(method, url, **kw):
        assert (method, url) == (
            "GET",
            "https://api.paystack.co/transaction/verify/" + ref,
        )
        state = attempts.pop(0)
        result = dict(data, status=state)
        if state == "timeout":
            raise httpx.ReadTimeout("timeout")
        if state == "wrong_reference":
            result.update(status="success", reference="b" * 32)
        if state == "domain":
            result.update(status="success", domain="live")
        return httpx.Response(
            200,
            request=httpx.Request(method, url),
            json={"status": True, "data": result},
        )

    monkeypatch.setattr(paystack.httpx, "request", verify)
    res = client.get(STATUS, params={"reference": ref, "status": "success"})
    if initial in {"wrong_reference", "timeout", "domain"}:
        assert res.status_code == 502
    else:
        assert res.json() == {"status": "pending" if initial == "pending" else "failed"}
    assert _state(db_session_factory, uid)[:3] == ("basic", None, 0)
    success = client.get(STATUS, params={"reference": ref})
    assert success.json() == {"status": "fulfilled"}
    assert success.headers["cache-control"] == "no-store"
    assert post(client, data).json() == {"status": "duplicate"}
    assert _state(db_session_factory, uid)[2] == 1
