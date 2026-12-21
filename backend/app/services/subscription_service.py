import logging
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.models import PaymentOrder, User, UserNotification
from .pesapal_service import PesapalError, pesapal_service

logger = logging.getLogger(__name__)


class SubscriptionService:
    def __init__(self) -> None:
        self._plans = {
            "professional_monthly": {
                "code": "professional_monthly",
                "tier": "professional",
                "name": "Professional Monthly",
                "currency": "KES",
                "amount": 300,
                "duration_days": 30,
                "features": [
                    "Skills gap scan",
                    "Career pathways",
                    "Advanced salary intelligence",
                ],
            },
            "enterprise_monthly": {
                "code": "enterprise_monthly",
                "tier": "enterprise",
                "name": "Enterprise Monthly",
                "currency": "KES",
                "amount": 5000,
                "duration_days": 30,
                "features": [
                    "Everything in Professional",
                    "Admin intelligence dashboard",
                    "Priority support",
                ],
            },
        }
        self._providers = {"stripe", "mpesa", "pesapal"}

    def list_plans(self) -> list[dict]:
        return list(self._plans.values())

    def _require_plan(self, plan_code: str) -> dict:
        plan = self._plans.get(plan_code)
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported subscription plan",
            )
        return plan

    def create_checkout(
        self,
        db: Session,
        user: User,
        plan_code: str,
        provider: str,
    ) -> dict:
        plan = self._require_plan(plan_code)

        if provider not in self._providers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported payment provider",
            )

        if provider == "pesapal" and not pesapal_service.is_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Pesapal payments are not configured",
            )

        # The order fixes what a later settlement must match (AUD-08).
        order = PaymentOrder(
            user_id=user.id,
            plan_code=plan_code,
            provider=provider,
            amount=plan["amount"],
            currency=plan["currency"],
            status="pending",
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        checkout_id = order.order_ref

        if provider == "pesapal":
            return self._start_pesapal_checkout(db, user, order, plan)

        # Placeholder URLs until real provider checkout lands (AUD-09).
        if provider == "stripe":
            checkout_url = f"https://checkout.stripe.com/pay/{checkout_id}"
        else:
            checkout_url = (
                "https://payments.nextstep.co.ke/mpesa"
                f"?checkout_id={checkout_id}&plan={plan_code}"
            )

        return {
            "checkout_id": checkout_id,
            "order_ref": checkout_id,
            "status": "pending",
            "provider": provider,
            "plan_code": plan_code,
            "amount": plan["amount"],
            "currency": plan["currency"],
            "checkout_url": checkout_url,
            "user_id": user.id,
        }

    def _start_pesapal_checkout(
        self,
        db: Session,
        user: User,
        order: PaymentOrder,
        plan: dict,
    ) -> dict:
        """Submit the persisted order to Pesapal and return its payment URL."""
        try:
            result = pesapal_service.submit_order(
                order_ref=order.order_ref,
                amount=order.amount,
                currency=order.currency,
                description=f"{plan['name']} - NextStep Careers",
                email=user.email,
                full_name=user.full_name,
                phone_number=getattr(user, "phone", None),
            )
        except PesapalError as exc:
            order.status = "failed"
            order.failure_reason = str(exc)[:255]
            db.commit()
            logger.warning(
                "Pesapal checkout failed for order %s: %s", order.order_ref, exc
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not start Pesapal checkout. Please try again.",
            ) from exc

        order.provider_ref = result["order_tracking_id"]
        db.commit()
        db.refresh(order)
        return {
            "checkout_id": order.order_ref,
            "order_ref": order.order_ref,
            "status": order.status,
            "provider": order.provider,
            "plan_code": order.plan_code,
            "amount": order.amount,
            "currency": order.currency,
            "checkout_url": result["redirect_url"],
            "order_tracking_id": result["order_tracking_id"],
            "user_id": user.id,
        }

    def activate_plan(self, db: Session, user: User, plan_code: str) -> dict:
        return self.activate_plan_by_user_id(db, user.id, plan_code)

    def _apply_entitlement(
        self,
        db: Session,
        user: User,
        plan: dict,
        source: str,
        order_ref: str | None = None,
    ) -> None:
        """Extend the user's plan and notify them. The caller commits."""
        now = datetime.utcnow()
        current_expiry = user.subscription_expires or now
        effective_start = current_expiry if current_expiry > now else now
        new_expiry = effective_start + timedelta(days=plan["duration_days"])

        user.subscription_tier = plan["tier"]
        user.subscription_expires = new_expiry

        data = {
            "plan_code": plan["code"],
            "subscription_tier": user.subscription_tier,
            "source": source,
        }
        if order_ref:
            data["order_ref"] = order_ref
        db.add(
            UserNotification(
                user_id=user.id,
                type="subscription_upgrade",
                title="Subscription upgraded",
                message=(
                    f"Your {plan['name']} plan is now active until "
                    f"{new_expiry.date().isoformat()}."
                ),
                data=data,
                delivered_via=["in_app"],
                delivery_status={"in_app": "delivered"},
            )
        )

    @staticmethod
    def _entitlement_result(user: User, plan_code: str) -> dict:
        return {
            "plan_code": plan_code,
            "subscription_tier": user.subscription_tier,
            "subscription_expires": user.subscription_expires.isoformat(),
        }

    def activate_plan_by_user_id(
        self,
        db: Session,
        user_id: int,
        plan_code: str,
    ) -> dict:
        """Manual administrator grant; customer access goes through orders."""
        plan = self._require_plan(plan_code)

        managed_user = db.execute(
            select(User).where(User.id == user_id).with_for_update()
        ).scalar_one_or_none()
        if managed_user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        self._apply_entitlement(db, managed_user, plan, source="admin_grant")
        db.commit()
        db.refresh(managed_user)

        return {
            "message": "Subscription activated successfully",
            **self._entitlement_result(managed_user, plan_code),
        }

    def _close_order(self, db: Session, order: PaymentOrder, reason: str) -> dict:
        """Mark a pending order rejected; a settlement that does not match
        its order never grants access, even if retried."""
        now = datetime.utcnow()
        result = db.execute(
            update(PaymentOrder)
            .where(PaymentOrder.id == order.id, PaymentOrder.status == "pending")
            .values(status="rejected", failure_reason=reason, updated_at=now)
        )
        db.commit()
        if result.rowcount != 1:
            return {"status": "duplicate", "order_ref": order.order_ref}
        logger.warning("Payment order %s rejected: %s", order.order_ref, reason)
        return {"status": "rejected", "order_ref": order.order_ref, "reason": reason}

    def fulfil_order(
        self,
        db: Session,
        *,
        provider: str,
        order_ref: str | None,
        provider_ref: str | None,
        paid: bool,
        amount: int | None,
        currency: str | None,
        user_id: int | None = None,
        plan_code: str | None = None,
    ) -> dict:
        """Grant a paid plan for a verified, settled provider notification.

        ``amount`` is in whole currency units. ``user_id`` and ``plan_code``
        are optional cross-checks from the provider's metadata; the order's
        own values are what is granted.
        """
        order = None
        if order_ref:
            order = db.execute(
                select(PaymentOrder).where(PaymentOrder.order_ref == str(order_ref))
            ).scalar_one_or_none()
        if order is None or order.provider != provider:
            return {"status": "unknown_order"}

        if order.status != "pending":
            return {
                "status": "duplicate",
                "order_ref": order.order_ref,
                "order_status": order.status,
            }

        if not paid:
            # Not settled yet: no grant and no state change.
            return {"status": "not_settled", "order_ref": order.order_ref}

        reasons = []
        if user_id is not None and str(user_id) != str(order.user_id):
            reasons.append("user mismatch")
        if plan_code is not None and plan_code != order.plan_code:
            reasons.append("plan mismatch")
        if amount is None or amount != order.amount:
            reasons.append("amount mismatch")
        if not currency or currency.upper() != order.currency.upper():
            reasons.append("currency mismatch")
        if not provider_ref:
            reasons.append("missing provider reference")
        plan = self._plans.get(order.plan_code)
        if plan is None:
            reasons.append("unknown plan")
        if reasons:
            return self._close_order(db, order, ", ".join(reasons))

        now = datetime.utcnow()
        try:
            claimed = db.execute(
                update(PaymentOrder)
                .where(PaymentOrder.id == order.id, PaymentOrder.status == "pending")
                .values(
                    status="fulfilled",
                    provider_ref=str(provider_ref),
                    fulfilled_at=now,
                    updated_at=now,
                )
            )
            if claimed.rowcount != 1:
                # Another delivery fulfilled or closed it first.
                db.rollback()
                return {"status": "duplicate", "order_ref": order.order_ref}

            user = db.execute(
                select(User).where(User.id == order.user_id).with_for_update()
            ).scalar_one()
            self._apply_entitlement(
                db, user, plan, source="payment", order_ref=order.order_ref
            )
            db.commit()
        except IntegrityError:
            # provider_ref already settled a different order: grant nothing.
            db.rollback()
            logger.warning(
                "Payment order %s: provider reference reused", order.order_ref
            )
            return {
                "status": "rejected",
                "order_ref": order.order_ref,
                "reason": "provider reference already used",
            }
        db.refresh(user)
        return {
            "status": "processed",
            "order_ref": order.order_ref,
            **self._entitlement_result(user, order.plan_code),
        }


subscription_service = SubscriptionService()
