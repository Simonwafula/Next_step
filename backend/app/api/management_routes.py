"""Aggregate inventory for staff. Never expose raw user or employer rows."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..db.models import User
from ..services.auth_service import get_current_user
from ..services.management_access import AUDIT_ROLES, management_role
from ..services.management_metrics import catalogue_snapshot

router = APIRouter(prefix="/api/management", tags=["management"])


def require_management(user: User = Depends(get_current_user)) -> str:
    role = management_role(user)
    if not role:
        raise HTTPException(status_code=403, detail="Management access required")
    return role


@router.get("/overview")
def overview(
    response: Response,
    role: str = Depends(require_management),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "private, no-store"
    return {"role": role, **catalogue_snapshot(db, include_audit=role in AUDIT_ROLES)}
