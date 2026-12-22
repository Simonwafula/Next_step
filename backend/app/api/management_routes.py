"""Staff inventory and company reporting with explicit read permissions."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..db.models import User
from ..services import (
    company_directory,
    market_report,
    requirement_directory,
    role_directory,
    vacancy_inventory,
)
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
    return {
        "role": role,
        "can_view_companies": role in AUDIT_ROLES,
        "can_view_catalogue": role in AUDIT_ROLES,
        **catalogue_snapshot(db, include_audit=role in AUDIT_ROLES),
    }


def require_directory(response: Response, role: str = Depends(require_management)):
    if role not in AUDIT_ROLES:
        raise HTTPException(status_code=403, detail="Directory access required")
    response.headers["Cache-Control"] = "private, no-store"
    return role


@router.get("/companies")
def companies(
    q: str = Query("", max_length=150),
    sector: str = Query("", max_length=100),
    location: str = Query("", max_length=100),
    group: Literal["all", "hiring", "registered", "captured", "no_active"] = "all",
    verified: bool | None = None,
    sort: Literal["active", "total", "name", "recent"] = "active",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    return company_directory.directory(
        db,
        q=q,
        sector=sector,
        location=location,
        group=group,
        verified=verified,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get("/companies/{company_id}")
def company_profile(
    company_id: int = Path(ge=1, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    result = company_directory.profile(db, company_id, show_plan=role == "admin")
    if result is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return result


@router.get("/companies/{company_id}/vacancies")
def company_vacancies(
    company_id: int = Path(ge=1, le=2147483647),
    state: Literal["all", "active", "inactive"] = "all",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    result = company_directory.vacancies(
        db, company_id, state=state, limit=limit, offset=offset
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return result


@router.get("/vacancies")
def inventory(
    q: str = Query("", max_length=150),
    state: Literal[
        "retained", "active", "inactive", "indexed", "merged", "pending"
    ] = "retained",
    missing: Literal["", "unlinked", "company", "role", "place", "salary", "any"] = "",
    location: str = Query("", max_length=100),
    sector: str = Query("", max_length=100),
    source: str = Query("", max_length=120),
    seniority: str = Query("", max_length=50),
    years: int | None = Query(None, ge=0, le=99),
    currency: str = Query("", max_length=10),
    paid: bool | None = None,
    since: date | None = None,
    until: date | None = None,
    skill: str = Query("", max_length=120),
    also_skill: str = Query("", max_length=120),
    education: str = Query("", max_length=120),
    title: str = Query("", max_length=120),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="Check the first seen dates")
    return vacancy_inventory.search(
        db,
        q=q,
        state=state,
        missing=missing,
        location=location,
        sector=sector,
        source=source,
        seniority=seniority,
        years=years,
        currency=currency,
        paid=paid,
        since=since,
        until=until,
        skill=skill,
        also_skill=also_skill,
        education=education,
        title=title,
        limit=limit,
        offset=offset,
    )


@router.get("/vacancies/{job_id}")
def vacancy_detail(
    job_id: int = Path(ge=1, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    record = vacancy_inventory.detail(db, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Posting not found")
    return record


@router.get("/roles")
def occupations(
    q: str = Query("", max_length=150),
    family: str = Query("", max_length=120),
    state: Literal["active", "all", "historical"] = "active",
    sort: Literal["active", "total", "employers", "title"] = "active",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    return role_directory.directory(
        db, q=q, family=family, state=state, sort=sort, limit=limit, offset=offset
    )


@router.get("/roles/{title_id}")
def occupation_profile(
    title_id: int = Path(ge=1, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    item = role_directory.profile(db, title_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Occupation not found")
    return item


@router.get("/requirements")
def requirements(
    kind: Literal["skill", "education"] = "skill",
    q: str = Query("", max_length=120),
    state: Literal["active", "all", "historical"] = "active",
    sort: Literal["active", "total", "employers", "roles", "name"] = "active",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    return requirement_directory.directory(
        db, kind=kind, q=q, state=state, sort=sort, limit=limit, offset=offset
    )


@router.get("/requirements/profile")
def requirement_profile(
    kind: Literal["skill", "education"],
    name: str = Query(min_length=1, max_length=120),
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    item = requirement_directory.profile(db, kind=kind, name=name)
    if item is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    return item


@router.get("/market")
def market(
    through: str = Query("", max_length=7),
    months: int = Query(3, ge=1, le=6),
    location: str = Query("", max_length=100),
    sector: str = Query("", max_length=100),
    source: str = Query("", max_length=120),
    sort: Literal["volume", "rising", "falling"] = "volume",
    role: str = Depends(require_directory),
    db: Session = Depends(get_db),
):
    try:
        end = market_report.period_end(through)
    except ValueError:
        raise HTTPException(
            status_code=422, detail="Choose a completed month in YYYY-MM format"
        ) from None
    return market_report.report(
        db,
        end=end,
        months=months,
        location=location,
        sector=sector,
        source=source,
        sort=sort,
    )
