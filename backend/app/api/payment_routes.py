import hashlib
import hmac
import json
import logging
import time
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..db.database import get_db
from ..db.models import PaymentOrder
from ..services.pesapal_service import PesapalError, pesapal_service
from ..services.subscription_service import subscription_service

logger = logging.getLogger(__name__)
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


_STRIPE_DEFAULT_TOLERANCE_SECONDS = 300


def _verify_stripe_signature(
    secret: str | None,
    payload: bytes,
    header: str | None,
    tolerance_seconds: int = _STRIPE_DEFAULT_TOLERANCE_SECONDS,
) -> None:
    """Verify a Stripe ``Stripe-Signature`` header (t=...,v1=...).

    AUD-09: Stripe signs ``f"{timestamp}." + payload`` with SHA-256 and sends
    one or more ``v1`` signatures (for secret rotation). The plain-HMAC
    helper above is not valid for Stripe, so real Stripe events were rejected.
    """
    if not header:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook secret not configured",
        )

    timestamp: str | None = None
    signatures: list[str] = []
    for part in header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)

    if timestamp is None or not signatures:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    try:
        timestamp_int = int(timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN) from exc

    if abs(int(time.time()) - timestamp_int) > tolerance_seconds:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    expected = hmac.new(
        secret.encode("utf-8"),
        f"{timestamp}.".encode("utf-8") + payload,
        hashlib.sha256,
    ).hexdigest()

    if not any(hmac.compare_digest(expected, sig) for sig in signatures):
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
    _verify_stripe_signature(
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


def _pesapal_value(params: dict, *keys: str) -> str | None:
    for key in keys:
        value = params.get(key)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    return None


def _pesapal_paid(status_payload: dict) -> bool:
    description = str(status_payload.get("payment_status_description") or "")
    code = str(status_payload.get("status_code") or "").strip()
    return description.strip().upper() == "COMPLETED" and code == "1"


async def _pesapal_request_params(request: Request) -> dict:
    """IPN/callback params can arrive as query, JSON, or form data."""
    params = dict(request.query_params)
    if request.method.upper() != "POST":
        return params
    body = await request.body()
    if not body:
        return params
    try:
        parsed = json.loads(body.decode("utf-8"))
        if isinstance(parsed, dict):
            params.update({k: str(v) for k, v in parsed.items() if v is not None})
            return params
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    try:
        form = parse_qs(body.decode("utf-8", errors="replace"))
        params.update({k: values[0] for k, values in form.items() if values})
    except Exception:  # pragma: no cover - malformed body is rejected below
        logger.warning("Pesapal IPN body could not be parsed")
    return params


def _settle_pesapal_payment(
    db: Session,
    *,
    tracking_id: str,
    merchant_reference: str,
) -> tuple[dict, dict | None]:
    """Verify a Pesapal payment with GetTransactionStatus, then fulfil it.

    Pesapal callbacks carry no status or signature, so the status API is the
    source of truth. ``fulfil_order`` still enforces order amount/currency/user.
    """
    order = db.execute(
        select(PaymentOrder).where(PaymentOrder.order_ref == str(merchant_reference))
    ).scalar_one_or_none()
    if order is None or order.provider != "pesapal":
        return {"status": "unknown_order", "order_ref": merchant_reference}, None

    if order.status != "pending":
        return {
            "status": "duplicate",
            "order_ref": order.order_ref,
            "order_status": order.status,
        }, None

    if order.provider_ref and str(order.provider_ref) != str(tracking_id):
        logger.warning("Pesapal tracking id mismatch for order %s", order.order_ref)
        return {
            "status": "rejected",
            "order_ref": order.order_ref,
            "reason": "order tracking mismatch",
        }, None

    status_payload = pesapal_service.get_transaction_status(tracking_id)
    status_reference = str(status_payload.get("merchant_reference") or "").strip()
    if status_reference != str(merchant_reference).strip():
        logger.warning(
            "Pesapal status merchant reference mismatch for order %s",
            merchant_reference,
        )
        return {
            "status": "rejected",
            "order_ref": merchant_reference,
            "reason": "merchant reference mismatch",
        }, status_payload

    outcome = subscription_service.fulfil_order(
        db,
        provider="pesapal",
        order_ref=merchant_reference,
        provider_ref=tracking_id,
        paid=_pesapal_paid(status_payload),
        amount=_whole_amount(status_payload.get("amount")),
        currency=status_payload.get("currency"),
    )
    return outcome, status_payload


@router.api_route("/webhooks/pesapal", methods=["GET", "POST"])
async def pesapal_ipn(request: Request, db: Session = Depends(get_db)):
    """Pesapal IPN (and callback URL) handler.

    Pesapal expects a JSON body with ``status`` 200 when the notification was
    processed, or 500 when our side had a problem and should be retried.
    """
    params = await _pesapal_request_params(request)
    tracking_id = _pesapal_value(
        params, "OrderTrackingId", "orderTrackingId", "order_tracking_id"
    )
    merchant_reference = _pesapal_value(
        params, "OrderMerchantReference", "orderMerchantReference", "order_ref"
    )
    notification_type = (
        _pesapal_value(params, "OrderNotificationType", "orderNotificationType")
        or "IPNCHANGE"
    )
    response_body = {
        "orderNotificationType": notification_type,
        "orderTrackingId": tracking_id or "",
        "orderMerchantReference": merchant_reference or "",
        "status": 200,
    }
    if not tracking_id or not merchant_reference:
        response_body["status"] = 500
        return response_body

    try:
        outcome, _ = _settle_pesapal_payment(
            db, tracking_id=tracking_id, merchant_reference=merchant_reference
        )
    except PesapalError as exc:
        logger.warning("Pesapal IPN verification failed: %s", exc)
        response_body["status"] = 500
        return response_body
    except Exception:
        logger.exception("Pesapal IPN processing failed")
        response_body["status"] = 500
        return response_body

    logger.info(
        "Pesapal IPN order=%s result=%s",
        merchant_reference,
        outcome.get("status"),
    )
    return response_body


@router.get("/pesapal/status")
async def pesapal_status(
    orderTrackingId: str | None = None,
    merchantReference: str | None = None,
    OrderTrackingId: str | None = None,
    OrderMerchantReference: str | None = None,
    db: Session = Depends(get_db),
):
    """Verify a Pesapal payment for the browser callback page.

    Public by design: it only reports the status of an order that the caller
    already has the tracking id and merchant reference for, and can only grant
    access to the order's own owner after Pesapal confirms settlement.
    """
    tracking_id = (orderTrackingId or OrderTrackingId or "").strip()
    reference = (merchantReference or OrderMerchantReference or "").strip()
    if not tracking_id or not reference:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Pesapal payment reference",
        )

    try:
        outcome, status_payload = _settle_pesapal_payment(
            db, tracking_id=tracking_id, merchant_reference=reference
        )
    except PesapalError as exc:
        logger.warning("Pesapal status verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not verify payment with Pesapal",
        ) from exc

    order = db.execute(
        select(PaymentOrder).where(PaymentOrder.order_ref == reference)
    ).scalar_one_or_none()
    result = dict(outcome)
    if order is not None:
        result["order_ref"] = order.order_ref
        result["order_status"] = order.status
        result["plan_code"] = order.plan_code
    if status_payload:
        result["payment_status"] = status_payload.get("payment_status_description")
        result["payment_status_code"] = status_payload.get("status_code")
        result["payment_method"] = status_payload.get("payment_method")
    return result
