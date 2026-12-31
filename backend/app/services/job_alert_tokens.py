"""Signed tokens for email job-alert unsubscribe links (TODO-F03)."""

from __future__ import annotations

import hashlib
import hmac

from ..core.config import settings

_PURPOSE = "job-alert-unsubscribe"


def _signature(alert_id: int, user_id: int) -> str:
    message = f"{_PURPOSE}:{alert_id}:{user_id}".encode("utf-8")
    key = settings.SECRET_KEY.encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def create_unsubscribe_token(alert_id: int, user_id: int) -> str:
    """Return a URL-safe token that can pause one alert for one user."""
    return f"{int(alert_id)}.{int(user_id)}.{_signature(alert_id, user_id)}"


def verify_unsubscribe_token(token: str) -> tuple[int, int] | None:
    """Return ``(alert_id, user_id)`` for a valid token, otherwise ``None``."""
    if not token or not isinstance(token, str):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        alert_id = int(parts[0])
        user_id = int(parts[1])
    except (TypeError, ValueError):
        return None
    if alert_id <= 0 or user_id <= 0:
        return None
    expected = _signature(alert_id, user_id)
    if not hmac.compare_digest(parts[2].encode("utf-8"), expected.encode("utf-8")):
        return None
    return alert_id, user_id
