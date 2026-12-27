"""Shared visitor session id for anonymous analytics.

One cookie (`ns_session`) ties a search request to the apply event that follows
it. The offline evaluation harness joins `SearchServingLog.session_id` with
`UserAnalytics.session_id` to measure search quality.
"""

from __future__ import annotations

import os
import uuid

from fastapi import Request, Response

from app.core.config import _PRODUCTION_ENVS

SESSION_COOKIE_NAME = "ns_session"
SESSION_COOKIE_MAX_AGE = 60 * 60 * 24 * 30


def _is_production() -> bool:
    return os.getenv("APP_ENV", "dev").strip().lower() in _PRODUCTION_ENVS


def _is_valid_session_id(value: str) -> bool:
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        return False
    return True


def resolve_session_id(request: Request) -> tuple[str, bool]:
    """Return the visitor session id and whether it is new."""
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id and _is_valid_session_id(session_id):
        return session_id, False
    return str(uuid.uuid4()), True


def set_session_cookie(response: Response, session_id: str) -> None:
    """Store the visitor session id for later search and apply requests."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=_is_production(),
        samesite="lax",
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
    )
