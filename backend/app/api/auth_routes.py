from typing import Dict, Any
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Form,
    Query,
    Request,
    Response,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field, field_validator
import hmac
import secrets

import httpx
import uuid

from ..db.database import get_db
from ..services.management_access import management_role
from ..services.auth_service import (
    auth_service,
    calculate_profile_completeness,
    get_current_user,
    is_admin_user,
)
from ..db.models import User
from ..core.config import settings
from ..core.rate_limiter import rate_limit
from ..services.email_service import is_email_configured, send_password_reset_email
from ..services.profile_fields import ProfileFieldError, validate_profile_update

router = APIRouter()


# Pydantic models for request/response
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(max_length=255)
    skills: dict[str, float] = Field(default_factory=dict)
    preferred_locations: list[str] = Field(default_factory=list)
    phone: str | None = None
    whatsapp_number: str | None = None

    @field_validator("full_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please enter your full name")
        return value.strip()


class UserResponse(BaseModel):
    id: int
    uuid: str
    email: str
    full_name: str
    phone: str | None = None
    whatsapp_number: str | None = None
    is_active: bool
    is_verified: bool
    subscription_tier: str
    created_at: str
    last_login: str | None = None
    is_admin: bool = False
    can_view_management: bool = False


class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user: UserResponse
    new_account: bool = False


class ProfileUpdate(BaseModel):
    # Semantic checks (phone format, URLs, levels, salary range) run in
    # profile_fields.validate_profile_update so each error names one field.
    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    current_role: str | None = Field(default=None, max_length=255)
    experience_level: str | None = Field(default=None, max_length=50)
    education: str | None = Field(default=None, max_length=5000)
    skills: Dict[str, float] | None = None
    career_goals: str | None = Field(default=None, max_length=5000)
    preferred_locations: list[str] | None = Field(default=None, max_length=20)
    salary_expectations: Dict[str, Any] | None = None
    certifications: list[str] | None = Field(default=None, max_length=30)
    linkedin_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class GoogleAuthUrlResponse(BaseModel):
    authorization_url: str


def _cookie_domain() -> str | None:
    domain = settings.AUTH_COOKIE_DOMAIN.strip()
    return domain or None


def _set_auth_cookies(
    response: Response, access_token: str, refresh_token: str
) -> None:
    common = {
        "httponly": True,
        "secure": settings.AUTH_COOKIE_SECURE,
        "samesite": settings.AUTH_COOKIE_SAMESITE,
        "path": settings.AUTH_COOKIE_PATH,
        "domain": _cookie_domain(),
    }
    response.set_cookie(
        key=settings.AUTH_COOKIE_ACCESS_NAME,
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **common,
    )
    response.set_cookie(
        key=settings.AUTH_COOKIE_REFRESH_NAME,
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        **common,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key=settings.AUTH_COOKIE_ACCESS_NAME,
        path=settings.AUTH_COOKIE_PATH,
        domain=_cookie_domain(),
    )
    response.delete_cookie(
        key=settings.AUTH_COOKIE_REFRESH_NAME,
        path=settings.AUTH_COOKIE_PATH,
        domain=_cookie_domain(),
    )


def build_token_response(db: Session, user: User) -> tuple[Dict[str, Any], str]:
    """Build the JSON login payload and the httponly-only refresh token."""
    tv = int(getattr(user, "token_version", 0) or 0)
    access_token = auth_service.create_access_token(
        data={"sub": user.id, "email": user.email, "tv": tv}
    )
    refresh_token = auth_service.create_refresh_token(
        data={"sub": user.id, "email": user.email, "tv": tv}
    )
    auth_service.update_last_login(db, user)
    payload = {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": UserResponse(
            id=user.id,
            uuid=user.uuid,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            whatsapp_number=user.whatsapp_number,
            is_active=user.is_active,
            is_verified=user.is_verified,
            subscription_tier=user.subscription_tier,
            created_at=user.created_at.isoformat(),
            last_login=user.last_login.isoformat() if user.last_login else None,
            is_admin=is_admin_user(user),
            can_view_management=management_role(user) is not None,
        ),
    }
    return payload, refresh_token


@router.post("/register", response_model=Token)
@rate_limit(max_requests=5, window_seconds=60)  # 5 registrations per minute per IP
async def register(
    request: Request,
    response: Response,
    user_data: UserCreate,
    db: Session = Depends(get_db),
):
    """Register a new user."""
    try:
        # Create user
        user = auth_service.create_user(
            db=db,
            email=user_data.email,
            password=user_data.password,
            full_name=user_data.full_name,
            phone=user_data.phone,
            whatsapp_number=user_data.whatsapp_number,
            skills=user_data.skills,
            preferred_locations=user_data.preferred_locations,
        )

        payload, refresh_token = build_token_response(db, user)
        payload["new_account"] = True
        _set_auth_cookies(response, payload["access_token"], refresh_token)
        return payload

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed",
        )


@router.post("/login", response_model=Token)
@rate_limit(max_requests=10, window_seconds=60)  # 10 login attempts per minute per IP
async def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Login user with email and password."""
    user = auth_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload, refresh_token = build_token_response(db, user)
    _set_auth_cookies(response, payload["access_token"], refresh_token)
    return payload


@router.post("/refresh", response_model=Token)
async def refresh_token(
    request: Request,
    response: Response,
    refresh_token: str | None = Form(None),
    db: Session = Depends(get_db),
):
    """Refresh access token using refresh token."""
    try:
        token = refresh_token or request.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token"
            )
        payload = auth_service.verify_token(token)

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type"
            )

        try:
            user_id = int(payload.get("sub"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            )
        user = auth_service.get_user_by_id(db, user_id)

        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
            )
        if not auth_service.token_version_matches(payload, user):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked",
            )

        auth_service.consume_refresh(db, token, payload["exp"])
        next_payload, next_refresh = build_token_response(db, user)
        _set_auth_cookies(response, next_payload["access_token"], next_refresh)
        return next_payload

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )


@router.post("/forgot-password")
@rate_limit(max_requests=3, window_seconds=60)  # 3 reset requests per minute per IP
async def forgot_password(
    request: Request, payload: PasswordResetRequest, db: Session = Depends(get_db)
):
    """Request a password reset email."""
    if settings.APP_ENV != "dev" and not is_email_configured():
        raise HTTPException(
            status_code=503,
            detail="Password reset email is currently unavailable. Please try again later.",
        )
    user = auth_service.get_user_by_email(db, payload.email)
    token = None
    if user:
        token = auth_service.create_password_reset_token(user)
        reset_url = f"{settings.PASSWORD_RESET_URL}?token={token}"
        send_password_reset_email(
            user.email, reset_url, settings.PASSWORD_RESET_EXPIRE_MINUTES
        )

    response = {"message": "If your account exists, check your inbox for a reset link."}
    if settings.APP_ENV == "dev" and token:
        response["reset_token"] = token
    return response


@router.post("/reset-password")
async def reset_password(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    """Reset password using a valid reset token."""
    token_payload = auth_service.verify_password_reset_token(payload.token)
    try:
        user_id = int(token_payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid reset token"
        )
    user = auth_service.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    if not auth_service.token_version_matches(token_payload, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid reset token",
        )
    auth_service.set_user_password(db, user, payload.new_password)
    return {"message": "Password updated successfully"}


OAUTH_STATE_COOKIE = "nextstep_oauth_state"


def _google_redirect_uri(requested: str | None) -> str:
    """Return the registered Google redirect URI.

    The redirect URI is fixed by configuration (it must match the one
    registered with Google).  A client-supplied value is accepted only when
    it is identical, so callers cannot steer the flow elsewhere.
    """
    configured = settings.GOOGLE_OAUTH_REDIRECT_URI
    if not configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth not configured",
        )
    if requested and requested != configured:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="redirect_uri does not match the registered callback",
        )
    return configured


@router.get("/google/url")
async def google_auth_url(
    response: Response,
    redirect_uri: str | None = Query(None),
    state: str | None = Query(None),
):
    """Get Google OAuth authorization URL.

    A random CSRF state token is generated, stored in an httponly cookie,
    and sent as the ``state`` parameter to Google.  The callback endpoint
    validates that the two match.
    """
    client_id = settings.GOOGLE_OAUTH_CLIENT_ID
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth not configured",
        )

    redirect = _google_redirect_uri(redirect_uri)

    # Generate a random state token for CSRF protection.
    csrf_state = secrets.token_urlsafe(32)

    params = {
        "client_id": client_id,
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
        "state": csrf_state,
    }

    query = httpx.QueryParams(params)
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{query}"

    # Store the state in a short-lived httponly cookie so we can validate it
    # when Google redirects back.
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=csrf_state,
        max_age=600,  # 10 minutes
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="lax",
        path=settings.AUTH_COOKIE_PATH,
        domain=_cookie_domain(),
    )

    return {"authorization_url": url}


@router.get("/google/callback", response_model=Token)
async def google_callback(
    request: Request,
    response: Response,
    code: str = Query(...),
    state: str | None = Query(None),
    redirect_uri: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Exchange Google OAuth code for tokens and sign in the user."""
    # Validate CSRF state token
    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
    if (
        not expected_state
        or not state
        or not hmac.compare_digest(expected_state, state)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing OAuth state parameter",
        )

    # Clear the state cookie now that it's been validated.
    response.delete_cookie(
        key=OAUTH_STATE_COOKIE,
        path=settings.AUTH_COOKIE_PATH,
        domain=_cookie_domain(),
    )

    client_id = settings.GOOGLE_OAUTH_CLIENT_ID
    client_secret = settings.GOOGLE_OAUTH_CLIENT_SECRET
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth not configured",
        )

    redirect = _google_redirect_uri(redirect_uri)

    async with httpx.AsyncClient(timeout=20) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Google token exchange failed",
            )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Google token missing"
            )

        userinfo_resp = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Google userinfo failed",
            )
        userinfo = userinfo_resp.json()

    email = userinfo.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account missing email",
        )
    if userinfo.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account email is not verified",
        )

    user = auth_service.get_user_by_email(db, email)
    new_account = user is None
    if user and not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")
    if not user:
        full_name = userinfo.get("name") or email.split("@")[0]
        random_password = uuid.uuid4().hex
        user = auth_service.create_user(
            db, email=email, password=random_password, full_name=full_name
        )
        user.is_verified = True
        db.commit()
        db.refresh(user)
    elif not user.is_verified:
        # The existing password was never proven to belong to this mailbox
        # owner; revoke it so a pre-registered account cannot be hijacked.
        auth_service.set_user_password(db, user, uuid.uuid4().hex)
        user.is_verified = True
        db.commit()

    payload, refresh_token = build_token_response(db, user)
    payload["new_account"] = new_account
    # Google OAuth is typically used by browsers; set cookies too.
    _set_auth_cookies(response, payload["access_token"], refresh_token)
    return payload


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information."""
    return UserResponse(
        id=current_user.id,
        uuid=current_user.uuid,
        email=current_user.email,
        full_name=current_user.full_name,
        phone=current_user.phone,
        whatsapp_number=current_user.whatsapp_number,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        subscription_tier=current_user.subscription_tier,
        created_at=current_user.created_at.isoformat(),
        last_login=current_user.last_login.isoformat()
        if current_user.last_login
        else None,
        is_admin=is_admin_user(current_user),
        can_view_management=management_role(current_user) is not None,
    )


@router.get("/profile")
async def get_user_profile(current_user: User = Depends(get_current_user)):
    """Get user profile information."""
    profile = current_user.profile
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
        )

    return {
        "phone": current_user.phone,
        "current_role": profile.current_role,
        "experience_level": profile.experience_level,
        "education": profile.education,
        "skills": profile.skills or {},
        "career_goals": profile.career_goals,
        "preferred_locations": profile.preferred_locations or [],
        "salary_expectations": profile.salary_expectations or {},
        "certifications": profile.certifications or [],
        "linkedin_url": profile.linkedin_url,
        "portfolio_url": profile.portfolio_url,
        "profile_completeness": profile.profile_completeness,
        "job_alert_preferences": profile.job_alert_preferences,
        "notification_preferences": profile.notification_preferences,
        "updated_at": profile.updated_at.isoformat(),
    }


PROFILE_RECORD_FIELDS = frozenset(
    {
        "current_role",
        "experience_level",
        "education",
        "skills",
        "career_goals",
        "preferred_locations",
        "salary_expectations",
        "certifications",
        "linkedin_url",
        "portfolio_url",
    }
)


@router.put("/profile")
async def update_user_profile(
    profile_data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update user profile information.

    Invalid input is rejected before anything is written, so a failed save
    leaves the stored profile unchanged.
    """
    profile = current_user.profile
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
        )

    update_data = profile_data.model_dump(exclude_unset=True)
    try:
        cleaned = validate_profile_update(update_data)
    except ProfileFieldError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if "full_name" in cleaned:
        current_user.full_name = cleaned["full_name"]
    if "phone" in cleaned:
        current_user.phone = cleaned["phone"]
    for field, value in cleaned.items():
        if field in PROFILE_RECORD_FIELDS:
            setattr(profile, field, value)

    # Recalculate profile completeness
    profile.profile_completeness = calculate_profile_completeness(current_user, profile)

    db.commit()
    db.refresh(profile)

    return {
        "message": "Profile updated successfully",
        "profile_completeness": profile.profile_completeness,
    }


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Revoke the caller's tokens server-side, then clear the session cookies.

    No valid access token is required: a browser whose 30-minute access
    token has lapsed must still be able to drop its 7-day refresh cookie.
    When a signed access or refresh token is present, its user's token
    version is bumped so copied refresh (and access) tokens stop working.
    """
    auth_header = request.headers.get("authorization", "")
    candidates = [
        auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else None,
        request.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME),
        request.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME),
    ]
    for token in candidates:
        if not token:
            continue
        try:
            payload = auth_service.verify_token(token)
        except HTTPException:
            continue
        if payload.get("type") not in {"access", "refresh"}:
            continue
        try:
            user_id = int(payload.get("sub"))
        except (TypeError, ValueError):
            continue
        if payload["type"] == "refresh":
            try:
                auth_service.consume_refresh(db, token, payload["exp"])
            except HTTPException:
                # A rotated refresh credential cannot revoke the replacement.
                continue
        if auth_service.revoke_user_tokens(db, user_id, int(payload.get("tv", 0))):
            break

    _clear_auth_cookies(response)
    return {"message": "Successfully logged out"}
