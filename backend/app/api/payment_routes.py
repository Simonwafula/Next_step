"""Paystack payment confirmation by signed event or authenticated return."""

import json
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..db.models import PaymentOrder, User
from ..services import paystack_service as paystack
from ..services.auth_service import get_current_user
from ..services.subscription_service import subscription_service

router = APIRouter()


def _settle(db: Session, data: dict) -> dict:
    """Only process data authenticated by Paystack, never browser parameters."""
    reference = data.get("reference")
    if not isinstance(reference, str) or not re.fullmatch("[0-9a-f]{32}", reference):
        return {"status": "unknown_order"}
    if data.get("domain") != paystack.mode() or data.get("status") != "success":
        return {"status": "not_settled"}
    amount = data.get("amount")
    transaction_id = data.get("id")
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    currency = data.get("currency")
    result = subscription_service.fulfil_order(
        db,
        provider="paystack",
        order_ref=reference,
        provider_ref=str(transaction_id)
        if type(transaction_id) is int and transaction_id > 0
        else None,
        paid=True,
        amount=amount // 100 if type(amount) is int and amount % 100 == 0 else None,
        currency=currency if isinstance(currency, str) else None,
        user_id=metadata.get("user_id") or "",
        plan_code=metadata.get("plan_code") or "",
    )
    return result


@router.post("/webhooks/paystack")
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    if not paystack.valid_signature(
        body,
        request.headers.get("paystack-signature", ""),
        request.headers.get("x-paystack-signature", ""),
    ):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        event = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid event") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid event")
    if event.get("event") != "charge.success":
        return {"status": "ignored"}
    if not isinstance(event.get("data"), dict):
        raise HTTPException(status_code=400, detail="Invalid charge")
    outcome = _settle(db, event["data"])
    return {"status": outcome["status"]}


@router.get("/paystack/status")
def paystack_status(
    reference: str,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    order = db.scalar(
        select(PaymentOrder).where(
            PaymentOrder.order_ref == reference,
            PaymentOrder.provider == "paystack",
            PaymentOrder.user_id == current_user.id,
        )
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "pending":
        return {"status": order.status}
    try:
        data = paystack.verify(order.order_ref)
    except paystack.PaystackError as exc:
        raise HTTPException(
            status_code=502, detail="Could not verify payment. Try again shortly."
        ) from exc
    if data.get("domain") != paystack.mode():
        raise HTTPException(status_code=502, detail="Could not confirm payment mode")
    if data["status"] in {"failed", "abandoned", "reversed"}:
        # Another attempt on the same checkout may still succeed.
        return {"status": "failed"}
    outcome = _settle(db, data)
    if outcome["status"] == "rejected":
        return {"status": "rejected"}
    db.refresh(order)
    return {"status": order.status}
