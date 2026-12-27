"""Paystack hosted checkout, transaction verification and signed notifications."""

import hashlib
import hmac
import json
import re
import time

import httpx

from ..core.config import settings
from ..db.models import PaymentOrder


class PaystackError(Exception):
    """The provider request failed or returned incomplete data."""


def mode() -> str:
    return "live" if settings.PAYSTACK_SECRET_KEY.startswith("sk_live_") else "test"


def configured() -> bool:
    # A successful sandbox transaction must never grant a production plan.
    production = settings.APP_ENV.strip().lower() in {"prod", "production"}
    return settings.PAYSTACK_SECRET_KEY.startswith(("sk_test_", "sk_live_")) and (
        not production or mode() == "live"
    )


def _request(method: str, path: str, **kwargs) -> dict:
    if not configured():
        raise PaystackError()
    try:
        response = httpx.request(
            method,
            f"https://api.paystack.co/transaction/{path}",
            headers={"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
            timeout=15,
            follow_redirects=False,
            **kwargs,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise PaystackError() from exc
    if (
        not isinstance(payload, dict)
        or payload.get("status") is not True
        or not isinstance(payload.get("data"), dict)
    ):
        raise PaystackError()
    return payload["data"]


def initialize(order: PaymentOrder, email: str) -> str:
    callback = settings.PAYSTACK_CALLBACK_URL
    data = _request(
        "POST",
        "initialize",
        json={
            "reference": order.order_ref,
            "email": email,
            "amount": str(order.amount * 100),
            "currency": order.currency,
            "channels": ["mobile_money", "card"],
            "callback_url": callback,
            "metadata": json.dumps(
                {
                    "user_id": str(order.user_id),
                    "plan_code": order.plan_code,
                    "cancel_action": f"{callback}?status=cancelled&reference={order.order_ref}",
                }
            ),
        },
    )
    url = data.get("authorization_url")
    if (
        data.get("reference") != order.order_ref
        or not isinstance(url, str)
        or not re.fullmatch(r"https://checkout\.paystack\.com/[a-zA-Z0-9_-]+", url)
    ):
        raise PaystackError()
    return url


def verify(reference: str) -> dict:
    data = _request("GET", f"verify/{reference}")
    if data.get("reference") != reference or not isinstance(data.get("status"), str):
        raise PaystackError()
    return data


def valid_signature(body: bytes, signature: str, legacy: str) -> bool:
    """Require timestamped signatures once a webhook secret is configured."""
    if not configured():
        return False
    secret = settings.PAYSTACK_WEBHOOK_SECRET
    if not secret:
        expected = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), body, hashlib.sha512)
        return hmac.compare_digest(expected.hexdigest().encode(), legacy.encode())

    fields = [part.strip().partition("=") for part in signature.split(",")]
    timestamps = [value for key, _, value in fields if key == "t"]
    if len(timestamps) != 1 or not re.fullmatch(r"[0-9]{1,12}", timestamps[0]):
        return False
    timestamp = timestamps[0]
    if abs(int(time.time()) - int(timestamp)) > 300:
        return False
    expected = (
        hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha512)
        .hexdigest()
        .encode()
    )
    for key, _, value in fields:
        kid, _, digest = value.partition(":")
        if (
            key == "v1"
            and kid.startswith("whk_")
            and hmac.compare_digest(expected, digest.encode())
        ):
            return True
    return False
