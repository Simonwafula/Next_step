"""Read-only management access, separate from administrative operations."""

import json

from ..core.config import settings
from ..services.auth_service import is_admin_user

# No role here grants access to require_admin() routes.
AUDIT_ROLES = frozenset({"admin", "manager", "analyst", "data_quality"})
STAFF_ROLES = (AUDIT_ROLES - {"admin"}) | {"finance", "viewer"}


def management_role(user) -> str | None:
    if not user or not user.is_active or not user.is_verified:
        return None
    if is_admin_user(user):
        return "admin"
    if not user.uuid:
        return None
    try:
        assignments = json.loads(settings.MANAGEMENT_ROLES)
    except (ValueError, TypeError):
        return None
    if not isinstance(assignments, dict):
        return None
    role = assignments.get(str(user.uuid))
    return role if isinstance(role, str) and role in STAFF_ROLES else None
