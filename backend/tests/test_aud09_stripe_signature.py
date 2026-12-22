"""AUD-09: Stripe webhook signatures use the ``t=...,v1=...`` scheme.

The previous verifier compared a plain HMAC of the raw body, which real Stripe
events never match. These tests pin the new verifier: a valid signed payload
passes, a plain HMAC, a stale timestamp, a missing component, and a wrong
secret all fail, and secret rotation (multiple v1) passes.
"""

import hashlib
import hmac
import time

import pytest
from fastapi import HTTPException

from app.api.payment_routes import _verify_stripe_signature

SECRET = "whsec_test_secret"


def _sign(timestamp: int, payload: bytes, secret: str = SECRET) -> str:
    mac = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={mac}"


def test_accepts_valid_stripe_signature() -> None:
    payload = b'{"type": "checkout.session.completed"}'
    header = _sign(int(time.time()), payload)
    _verify_stripe_signature(SECRET, payload, header)  # must not raise


def test_accepts_rotation_with_multiple_v1() -> None:
    payload = b'{"id": "evt_1"}'
    ts = int(time.time())

    def mac(secret: str) -> str:
        return hmac.new(
            secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256
        ).hexdigest()

    # Old secret being rotated out plus the current secret: one valid v1 is enough.
    header = f"t={ts},v1={mac('whsec_old')},v1={mac(SECRET)}"
    _verify_stripe_signature(SECRET, payload, header)


def test_rejects_plain_hmac_of_body() -> None:
    payload = b'{"type": "checkout.session.completed"}'
    plain = hmac.new(SECRET.encode(), payload, hashlib.sha256).hexdigest()
    with pytest.raises(HTTPException) as exc:
        _verify_stripe_signature(SECRET, payload, f"t={int(time.time())},v1={plain}")
    assert exc.value.status_code == 403


def test_rejects_wrong_secret() -> None:
    payload = b'{"id": "evt_x"}'
    header = _sign(int(time.time()), payload, secret="whsec_wrong")
    with pytest.raises(HTTPException) as exc:
        _verify_stripe_signature(SECRET, payload, header)
    assert exc.value.status_code == 403


def test_rejects_stale_timestamp() -> None:
    payload = b'{"id": "evt_y"}'
    header = _sign(int(time.time()) - 3600, payload)
    with pytest.raises(HTTPException) as exc:
        _verify_stripe_signature(SECRET, payload, header)
    assert exc.value.status_code == 403


def test_rejects_missing_timestamp_or_signature() -> None:
    payload = b'{"id": "evt_z"}'
    with pytest.raises(HTTPException):
        _verify_stripe_signature(SECRET, payload, "v1=deadbeef")
    with pytest.raises(HTTPException):
        _verify_stripe_signature(SECRET, payload, "t=123")
    with pytest.raises(HTTPException):
        _verify_stripe_signature(SECRET, payload, None)
