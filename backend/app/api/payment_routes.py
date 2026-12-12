import hashlib
import hmac
import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..core.config import settings
from ..db.database import get_db
from ..services.subscription_service import subscription_service

router = APIRouter()


def _verify_webhook_signature(
    secret: str | None,
    payload: bytes,
    provided_signature: str | None,
) -> None:
    if not provided_signature:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook secret not configured",
        )

    normalized_signature = provided_signature.strip()
    if "=" in normalized_signature:
        normalized_signature = normalized_signature.split("=", 1)[1]

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(normalized_signature, expected_signature):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)


def _parse_json_payload(payload: bytes) -> dict:
    try:
        return json.loads(payload.decode("utf-8") or "{}")
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        ) from exc


def _optional_user_id(value) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user_id in payment reference",
        ) from exc


def _stripe_whole_amount(amount_total) -> int | None:
    """Stripe reports KES in minor units (cents); plans use whole shillings."""
    if isinstance(amount_total, bool) or not isinstance(amount_total, int):
        return None
    if amount_total % 100:
        return None
    return amount_total // 100


def _whole_amount(value) -> int | None:
    """Accept whole-unit amounts such as 300, "300", or 300.0 only."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not number.is_integer():
        return None
    return int(number)


STRIPE_SETTLEMENT_EVENTS = {
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
}


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    _verify_webhook_signature(
        settings.STRIPE_WEBHOOK_SECRET,
        payload,
        request.headers.get("Stripe-Signature"),
    )

    event = _parse_json_payload(payload)
    if event.get("type") not in STRIPE_SETTLEMENT_EVENTS:
        return {"status": "ignored"}

    session = (event.get("data") or {}).get("object") or {}
    metadata = session.get("metadata") or {}
    return subscription_service.fulfil_order(
        db,
        provider="stripe",
        order_ref=session.get("client_reference_id") or metadata.get("order_ref"),
        provider_ref=session.get("id"),
        paid=session.get("payment_status") == "paid",
        amount=_stripe_whole_amount(session.get("amount_total")),
        currency=session.get("currency"),
        user_id=_optional_user_id(metadata.get("user_id")),
        plan_code=metadata.get("plan_code"),
    )


@router.post("/webhooks/mpesa")
async def mpesa_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    _verify_webhook_signature(
        settings.MPESA_WEBHOOK_SECRET,
        payload,
        request.headers.get("X-Mpesa-Signature"),
    )

    event = _parse_json_payload(payload)
    reference = event.get("reference") or {}
    return subscription_service.fulfil_order(
        db,
        provider="mpesa",
        order_ref=reference.get("order_ref"),
        provider_ref=event.get("receipt"),
        paid=str(event.get("status", "")).upper() == "SUCCESS",
        amount=_whole_amount(event.get("amount")),
        currency=event.get("currency") or "KES",
        user_id=_optional_user_id(reference.get("user_id")),
        plan_code=reference.get("plan_code"),
    )
