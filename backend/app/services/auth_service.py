import hashlib
from datetime import UTC, datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
import uuid
import secrets

from ..db.models import ConsumedRefreshToken, User, UserProfile
from ..db.database import get_db
from ..core.config import settings


def _password_schemes():
    try:
        import bcrypt as _bcrypt  # noqa: F401

        if not getattr(_bcrypt, "__about__", None):
            raise RuntimeError("bcrypt metadata unavailable")
        return ["bcrypt", "pbkdf2_sha256"]
    except Exception:
        return ["pbkdf2_sha256"]


# Password hashing
pwd_context = CryptContext(schemes=_password_schemes(), deprecated="auto")

# JWT settings
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS
PASSWORD_RESET_EXPIRE_MINUTES = settings.PASSWORD_RESET_EXPIRE_MINUTES

# Security scheme
# auto_error=False allows get_current_user_optional to work for unauthenticated users
security = HTTPBearer(auto_error=False)


def calculate_profile_completeness(user: User, profile: UserProfile) -> float:
    """Calculate profile completeness percentage over 12 weighted-equally fields."""
    total_fields = 12
    completed_fields = 0

    # Basic user info
    if user.full_name:
        completed_fields += 1
    if user.email:
        completed_fields += 1
    if user.phone:
        completed_fields += 1

    # Profile info
    if profile.current_role:
        completed_fields += 1
    if profile.experience_level:
        completed_fields += 1
    if profile.education:
        completed_fields += 1
    if profile.skills:
        completed_fields += 1
    if profile.career_goals:
        completed_fields += 1
    if profile.preferred_locations:
        completed_fields += 1
    if profile.salary_expectations:
        completed_fields += 1
    if profile.certifications:
        completed_fields += 1
    if profile.linkedin_url or profile.portfolio_url:
        completed_fields += 1

    return round((completed_fields / total_fields) * 100, 1)


class AuthService:
    def __init__(self):
        self.pwd_context = pwd_context

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return self.pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        """Hash a password."""
        return self.pwd_context.hash(password)

    def create_access_token(
        self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create a JWT access token."""
        to_encode = data.copy()
        if "sub" in to_encode:
            to_encode["sub"] = str(to_encode["sub"])
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

        to_encode.update(
            {"exp": expire, "type": "access", "tv": to_encode.get("tv", 0)}
        )
        encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """Create a JWT refresh token."""
        to_encode = data.copy()
        if "sub" in to_encode:
            to_encode["sub"] = str(to_encode["sub"])
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        to_encode.update(
            {
                "exp": expire,
                "type": "refresh",
                "jti": uuid.uuid4().hex,
                "tv": to_encode.get("tv", 0),
            }
        )
        encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    @staticmethod
    def token_version_matches(payload: Dict[str, Any], user: User) -> bool:
        """Return True when the token was issued for the user's current version."""
        token_tv = int(payload.get("tv", 0) or 0)
        user_tv = int(getattr(user, "token_version", 0) or 0)
        return token_tv == user_tv

    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode a JWT token."""
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

    def create_password_reset_token(self, user: User) -> str:
        """Create a password reset token."""
        expire = datetime.utcnow() + timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES)
        to_encode = {
            "sub": str(user.id),
            "email": user.email,
            "type": "password_reset",
            "tv": int(getattr(user, "token_version", 0) or 0),
            "exp": expire,
        }
        return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)

    def verify_password_reset_token(self, token: str) -> Dict[str, Any]:
        """Verify password reset token."""
        payload = self.verify_token(token)
        if payload.get("type") != "password_reset":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid reset token",
            )
        return payload

    def get_user_by_email(self, db: Session, email: str) -> Optional[User]:
        """Get user by email."""
        email = email.strip()
        stmt = select(User).where(func.lower(User.email) == email.lower())
        matches = db.execute(stmt.limit(2)).scalars().all()
        if len(matches) < 2:
            return matches[0] if matches else None
        # Never merge distinct legacy accounts that differ only in case.
        return db.execute(select(User).where(User.email == email)).scalar_one_or_none()

    def get_user_by_id(self, db: Session, user_id: int) -> Optional[User]:
        """Get user by ID."""
        stmt = select(User).where(User.id == user_id)
        return db.execute(stmt).scalar_one_or_none()

    def authenticate_user(
        self, db: Session, email: str, password: str
    ) -> Optional[User]:
        """Authenticate a user with email and password."""
        user = self.get_user_by_email(db, email)
        if not user or not user.is_active:
            return None
        if not self.verify_password(password, user.hashed_password):
            return None
        return user

    def create_user(
        self,
        db: Session,
        email: str,
        password: str,
        full_name: str,
        phone: Optional[str] = None,
        whatsapp_number: Optional[str] = None,
        skills: dict[str, float] | None = None,
        preferred_locations: list[str] | None = None,
    ) -> User:
        """Create a new user."""
        email = email.strip().lower()
        if db.scalar(select(User.id).where(func.lower(User.email) == email)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Create user
        hashed_password = self.get_password_hash(password)
        user = User(
            uuid=str(uuid.uuid4()),
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            phone=phone,
            whatsapp_number=whatsapp_number or phone,
            is_active=True,
            is_verified=False,
            subscription_tier="basic",
        )

        user.profile = self.new_profile(user, skills, preferred_locations)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if self.get_user_by_email(db, email):
                raise HTTPException(status_code=400, detail="Email already registered")
            raise
        return user

    @staticmethod
    def new_profile(user: User, skills=None, preferred_locations=None) -> UserProfile:
        profile = UserProfile(
            skills=skills or {},
            preferred_locations=preferred_locations or [],
            job_alert_preferences={
                "enabled": True,
                "frequency": "daily",
                "methods": ["email"],
            },
            notification_preferences={
                "job_alerts": True,
                "career_advice": True,
                "marketing": False,
            },
            privacy_settings={
                "profile_public": False,
                "show_salary_expectations": False,
            },
        )

        profile.profile_completeness = calculate_profile_completeness(user, profile)
        return profile

    def update_last_login(self, db: Session, user: User):
        """Update user's last login timestamp."""
        # Repair accounts left without profiles by older, two-commit signups.
        if user.profile is None:
            user.profile = self.new_profile(user)
        user.last_login = datetime.utcnow()
        db.commit()

    @staticmethod
    def consume_refresh(db: Session, token: str, expires: int) -> None:
        """Claim the verified JWT once, in the same transaction as last_login."""
        # Hash the signed header and payload. This also covers pre-jti cookies.
        digest = hashlib.sha256(token.rsplit(".", 1)[0].encode()).hexdigest()
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
        db.execute(
            delete(ConsumedRefreshToken).where(ConsumedRefreshToken.expires_at < cutoff)
        )
        db.add(
            ConsumedRefreshToken(
                digest=digest,
                expires_at=datetime.fromtimestamp(expires, UTC).replace(tzinfo=None),
            )
        )
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=401, detail="Refresh token already used"
            ) from None

    def set_user_password(self, db: Session, user: User, new_password: str):
        """Claim the current version and change the password atomically."""
        result = db.execute(
            update(User)
            .where(User.id == user.id, User.token_version == user.token_version)
            .values(
                hashed_password=self.get_password_hash(new_password),
                token_version=User.token_version + 1,
            )
        )
        if not result.rowcount:
            db.rollback()
            raise HTTPException(status_code=401, detail="Invalid reset token")
        db.commit()

    @staticmethod
    def revoke_user_tokens(db: Session, user_id: int, version: int) -> bool:
        """Only a current session can invalidate the account's sessions."""
        result = db.execute(
            update(User)
            .where(User.id == user_id, User.token_version == version)
            .values(token_version=User.token_version + 1)
        )
        db.commit()
        return bool(result.rowcount)


# Global auth service instance
auth_service = AuthService()


def is_admin_user(user: User) -> bool:
    """Admin = active, verified account whose email is provisioned in ADMIN_EMAILS.

    Requiring ``is_verified`` stops anyone who registers an admin address with
    a password (accounts start unverified) from inheriting admin rights.
    """
    admin_emails = {
        email.strip().lower()
        for email in settings.ADMIN_EMAILS.split(",")
        if email.strip()
    }
    if not admin_emails or user is None:
        return False
    if not getattr(user, "is_active", False) or not getattr(user, "is_verified", False):
        return False
    return (getattr(user, "email", "") or "").lower() in admin_emails


def verify_provisioned_admin(db: Session, email: str) -> dict:
    """Mark an existing account verified if its email is in ADMIN_EMAILS.

    Operator bootstrap for admin access when Google sign-in and email
    verification are unavailable. Never creates accounts or sets passwords.
    """
    target = (email or "").strip().lower()
    provisioned = {
        e.strip().lower() for e in settings.ADMIN_EMAILS.split(",") if e.strip()
    }
    if target not in provisioned:
        return {"status": "refused", "reason": "email not listed in ADMIN_EMAILS"}
    user = db.execute(
        select(User).where(func.lower(User.email) == target)
    ).scalar_one_or_none()
    if user is None:
        return {
            "status": "refused",
            "reason": "no account with this email; register first",
        }
    if not user.is_active:
        return {"status": "refused", "reason": "account is inactive"}
    already = bool(user.is_verified)
    user.is_verified = True
    db.commit()
    return {
        "status": "ok",
        "already_verified": already,
        "is_admin": is_admin_user(user),
    }


# Dependency to get current user
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """Get current authenticated user."""
    token: str | None = credentials.credentials if credentials else None
    if not token:
        token = request.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = auth_service.verify_token(token)
    # Only access tokens authorize API requests; refresh and password-reset
    # tokens are confined to their own endpoints.
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_raw = payload.get("sub")
    if user_id_raw is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_id = int(user_id_raw)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = auth_service.get_user_by_id(db, user_id=user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user"
        )
    if not auth_service.token_version_matches(payload, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# Optional dependency for routes that work with or without authentication
async def get_current_user_optional(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Get current user if authenticated, None otherwise."""
    try:
        return await get_current_user(request, credentials, db)
    except HTTPException:
        return None


# Dependency to check subscription tier
def require_subscription(required_tier: str = "professional"):
    """Dependency to check if user has required subscription tier."""

    async def check_subscription(
        current_user: User = Depends(get_current_user),
    ) -> User:
        tier_hierarchy = {"basic": 0, "professional": 1, "enterprise": 2}

        user_tier_level = tier_hierarchy.get(current_user.subscription_tier, 0)
        required_tier_level = tier_hierarchy.get(required_tier, 1)

        if user_tier_level < required_tier_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This feature requires {required_tier} subscription",
            )

        # Check if subscription is still valid
        if (
            current_user.subscription_expires
            and current_user.subscription_expires < datetime.utcnow()
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Subscription has expired"
            )

        return current_user

    return check_subscription


# Dependency to enforce admin access
def require_admin():
    async def check_admin(current_user: User = Depends(get_current_user)) -> User:
        if not is_admin_user(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required",
            )
        return current_user

    return check_admin


# API Key authentication for server-to-server or script access
def verify_api_key(api_key: str) -> bool:
    """
    Verify API key against configured admin API key.
    Uses constant-time comparison to prevent timing attacks.
    """
    configured_key = getattr(settings, "ADMIN_API_KEY", None)
    if not configured_key:
        return False

    # Use constant-time comparison
    return secrets.compare_digest(api_key, configured_key)


async def get_api_key_user(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """
    Authenticate via API key header for admin access.
    Returns a synthetic admin user for API key auth.
    """
    if not x_api_key:
        return None

    if not verify_api_key(x_api_key):
        return None

    # Return synthetic admin user for API key auth
    # This avoids needing a real user account for scripts
    class APIKeyUser:
        id = 0
        uuid = "api-key-admin"
        email = "api-admin@system.local"
        full_name = "API Key Admin"
        is_active = True
        is_verified = True
        subscription_tier = "enterprise"
        subscription_expires = None

    return APIKeyUser()


def require_admin_or_api_key():
    """
    Dependency that allows either JWT admin auth or API key auth.
    Useful for admin endpoints that need to be accessible by both
    logged-in admins and automated scripts.
    """

    async def check_auth(
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
        x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
        db: Session = Depends(get_db),
    ):
        # Try API key auth first
        if x_api_key:
            if verify_api_key(x_api_key):

                class APIKeyUser:
                    id = 0
                    uuid = "api-key-admin"
                    email = "api-admin@system.local"
                    full_name = "API Key Admin"
                    is_active = True
                    is_verified = True
                    subscription_tier = "enterprise"
                    subscription_expires = None

                return APIKeyUser()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key"
            )

        # Fall back to JWT auth
        if not credentials and not request.cookies.get(
            settings.AUTH_COOKIE_ACCESS_NAME
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required (Bearer token or X-API-Key header)",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = await get_current_user(request, credentials, db)
        if not is_admin_user(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
            )
        return user

    return check_auth
