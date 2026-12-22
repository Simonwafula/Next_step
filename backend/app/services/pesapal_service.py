"""Pesapal API 3.0 client (token, IPN registration, checkout, status).

Docs: https://developer.pesapal.com/how-to-integrate/e-commerce/api-30-json/api-reference

Checkout calls are synchronous to match the rest of the payment service. The
caller runs them from a sync FastAPI endpoint so they execute in the threadpool.
"""

import logging
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from ..core.config import settings

logger = logging.getLogger(__name__)

SANDBOX_BASE_URL = "https://cybqa.pesapal.com/pesapalv3"
LIVE_BASE_URL = "https://pay.pesapal.com/v3"
TOKEN_SAFETY_MARGIN_SECONDS = 30


class PesapalError(RuntimeError):
    """Raised when Pesapal cannot be reached or returns an error."""


def _parse_expiry(value: Any) -> float:
    """Return the token expiry as a POSIX timestamp; fall back to 4 minutes."""
    fallback = time.time() + 240
    if not value:
        return fallback
    text = str(value).strip().replace("Z", "+00:00")
    # .NET timestamps can have 7 fractional digits; trim to microseconds.
    text = re.sub(r"(\.\d{6})\d+", r"\1", text)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return fallback
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _error_text(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if isinstance(error, dict):
        message = error.get("message") or error.get("error_type")
        if message:
            return str(message)
    elif error:
        return str(error)
    return None


class PesapalService:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._token: str | None = None
        self._token_expires_at: float = 0.0
        self._ipn_id: str | None = None
        self._ipn_cache_key: tuple[str, str, str, str] | None = None

    def _reset_cache(self) -> None:
        """Clear cached credentials (used by tests and after config changes)."""
        with self._lock:
            self._token = None
            self._token_expires_at = 0.0
            self._ipn_id = None
            self._ipn_cache_key = None

    def is_configured(self) -> bool:
        return bool(
            (settings.PESAPAL_CONSUMER_KEY or "").strip()
            and (settings.PESAPAL_CONSUMER_SECRET or "").strip()
        )

    def _base_url(self) -> str:
        if settings.PESAPAL_BASE_URL:
            return settings.PESAPAL_BASE_URL.rstrip("/")
        env = (settings.PESAPAL_ENV or "sandbox").strip().lower()
        if env in {"live", "production", "prod"}:
            return LIVE_BASE_URL
        return SANDBOX_BASE_URL

    def _require_config(self) -> None:
        if not self.is_configured():
            raise PesapalError("Pesapal is not configured")

    def _send(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        url = f"{self._base_url()}{path}"
        try:
            with httpx.Client(
                timeout=settings.PESAPAL_TIMEOUT_SECONDS, follow_redirects=True
            ) as client:
                return client.request(method, url, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            logger.warning("Pesapal %s %s failed: %s", method, path, exc)
            raise PesapalError("Pesapal request failed") from exc

    @staticmethod
    def _decode(response: httpx.Response, path: str) -> Any:
        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning(
                "Pesapal %s returned non-JSON response (HTTP %s)",
                path,
                response.status_code,
            )
            raise PesapalError("Pesapal returned an invalid response") from exc

        error_text = _error_text(payload)
        status_value = payload.get("status") if isinstance(payload, dict) else None
        status_ok = status_value is None or str(status_value) == "200"
        if response.status_code >= 400 or not status_ok or error_text:
            logger.warning(
                "Pesapal %s failed (HTTP %s, status=%s): %s",
                path,
                response.status_code,
                status_value,
                error_text or payload,
            )
            raise PesapalError(error_text or "Pesapal returned an error")
        return payload

    def _get_token(self, *, force_refresh: bool = False) -> str:
        self._require_config()
        with self._lock:
            now = time.time()
            if not force_refresh and self._token and now < self._token_expires_at:
                return self._token

            response = self._send(
                "POST",
                "/api/Auth/RequestToken",
                json={
                    "consumer_key": settings.PESAPAL_CONSUMER_KEY,
                    "consumer_secret": settings.PESAPAL_CONSUMER_SECRET,
                },
            )
            payload = self._decode(response, "/api/Auth/RequestToken")
            token = payload.get("token") if isinstance(payload, dict) else None
            if not token:
                logger.warning("Pesapal token response had no token")
                raise PesapalError("Pesapal did not return an access token")

            expires_at = _parse_expiry(payload.get("expiryDate"))
            self._token = str(token)
            self._token_expires_at = max(
                expires_at - TOKEN_SAFETY_MARGIN_SECONDS, now + 30
            )
            return self._token

    def _authorized_request(self, method: str, path: str, **kwargs: Any) -> Any:
        token = self._get_token()
        response = self._send(method, path, token=token, **kwargs)
        if response.status_code == 401:
            # Tokens last 5 minutes; refresh once if the cached one expired.
            token = self._get_token(force_refresh=True)
            response = self._send(method, path, token=token, **kwargs)
        return self._decode(response, path)

    def _get_notification_id(self) -> str:
        configured = (settings.PESAPAL_NOTIFICATION_ID or "").strip()
        if configured:
            return configured

        ipn_url = (settings.PESAPAL_IPN_URL or "").strip()
        if not ipn_url:
            raise PesapalError("PESAPAL_IPN_URL is not configured")
        notification_type = (
            (settings.PESAPAL_IPN_NOTIFICATION_TYPE or "POST").strip().upper()
        )
        if notification_type not in {"GET", "POST"}:
            notification_type = "POST"

        cache_key = (
            self._base_url(),
            ipn_url.rstrip("/"),
            notification_type,
            settings.PESAPAL_CONSUMER_KEY or "",
        )
        with self._lock:
            if self._ipn_id and self._ipn_cache_key == cache_key:
                return self._ipn_id

            existing = self._authorized_request("GET", "/api/URLSetup/GetIpnList")
            ipn_id = None
            if isinstance(existing, list):
                for entry in existing:
                    if not isinstance(entry, dict):
                        continue
                    entry_url = str(entry.get("url") or "").rstrip("/")
                    if entry_url == ipn_url.rstrip("/") and entry.get("ipn_id"):
                        ipn_id = str(entry["ipn_id"])
                        break

            if not ipn_id:
                registered = self._authorized_request(
                    "POST",
                    "/api/URLSetup/RegisterIPN",
                    json={
                        "url": ipn_url,
                        "ipn_notification_type": notification_type,
                    },
                )
                ipn_id = (
                    str(registered.get("ipn_id"))
                    if isinstance(registered, dict) and registered.get("ipn_id")
                    else None
                )
            if not ipn_id:
                raise PesapalError("Pesapal did not return an IPN notification id")

            self._ipn_id = ipn_id
            self._ipn_cache_key = cache_key
            return ipn_id

    def submit_order(
        self,
        *,
        order_ref: str,
        amount: int,
        currency: str,
        description: str,
        email: str | None,
        full_name: str | None = None,
        phone_number: str | None = None,
    ) -> dict:
        """Create a Pesapal order and return its tracking id and redirect URL."""
        self._require_config()
        notification_id = self._get_notification_id()

        name_parts = (full_name or "").strip().split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
        billing_address = {
            "email_address": (email or "").strip(),
            "phone_number": (phone_number or "").strip(),
            "country_code": "KE",
            "first_name": first_name,
            "middle_name": "",
            "last_name": last_name,
            "line_1": "",
            "line_2": "",
            "city": "",
            "state": "",
            "postal_code": "",
            "zip_code": "",
        }
        if not billing_address["email_address"] and not billing_address["phone_number"]:
            raise PesapalError("Pesapal requires a customer email or phone number")

        payload = {
            "id": order_ref[:50],
            "currency": currency.upper(),
            "amount": float(amount),
            "description": description[:100],
            "callback_url": settings.PESAPAL_CALLBACK_URL,
            "cancellation_url": settings.PESAPAL_CANCELLATION_URL,
            "redirect_mode": "TOP_WINDOW",
            "notification_id": notification_id,
            "billing_address": billing_address,
        }
        response = self._authorized_request(
            "POST", "/api/Transactions/SubmitOrderRequest", json=payload
        )
        if not isinstance(response, dict):
            raise PesapalError("Pesapal returned an invalid order response")
        redirect_url = response.get("redirect_url")
        tracking_id = response.get("order_tracking_id")
        if not redirect_url or not tracking_id:
            logger.warning("Pesapal order response missing redirect/tracking id")
            raise PesapalError("Pesapal did not return a checkout URL")
        return {
            "order_tracking_id": str(tracking_id),
            "redirect_url": str(redirect_url),
        }

    def get_transaction_status(self, order_tracking_id: str) -> dict:
        """Fetch the authoritative status for a Pesapal order tracking id."""
        self._require_config()
        if not order_tracking_id:
            raise PesapalError("Missing Pesapal order tracking id")
        path = "/api/Transactions/GetTransactionStatus"
        token = self._get_token()
        response = self._send(
            "GET", path, token=token, params={"orderTrackingId": order_tracking_id}
        )
        if response.status_code == 401:
            token = self._get_token(force_refresh=True)
            response = self._send(
                "GET", path, token=token, params={"orderTrackingId": order_tracking_id}
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise PesapalError("Pesapal returned an invalid status response") from exc
        if not isinstance(payload, dict):
            raise PesapalError("Pesapal returned an invalid status response")

        # Pesapal reports a still-pending order as status "500" with error code
        # payment_details_not_found ("Pending Payment"). That is a valid
        # not-settled status, not an upstream failure.
        error = payload.get("error")
        error_code = error.get("code") if isinstance(error, dict) else None
        error_text = _error_text(payload)
        pending = error_code == "payment_details_not_found" or (
            (error_text or "").strip().lower() == "pending payment"
        )
        status_ok = str(payload.get("status")) == "200"
        if response.status_code >= 400 or not (status_ok or pending):
            logger.warning(
                "Pesapal %s failed (HTTP %s, status=%s): %s",
                path,
                response.status_code,
                payload.get("status"),
                error_text or payload,
            )
            raise PesapalError(error_text or "Pesapal returned an error")
        return payload


pesapal_service = PesapalService()
