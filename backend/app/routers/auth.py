from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.database import Agency, User, UserRole
from app.permissions import get_current_user, public_policy, require_permission
from app.services.auth import (
    InvalidTokenError,
    TokenReuseError,
    create_access_token,
    hash_password,
    issue_refresh_token,
    revoke_refresh_token,
    rotate_refresh_token,
    validate_password_policy,
    verify_google_id_token,
    verify_password,
)
from app.services.rate_limit import login_rate_limiter

router = APIRouter(prefix="/api", tags=["auth"])

REFRESH_COOKIE_NAME = "refresh_token"


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=10, max_length=128)
    organization: Optional[str] = Field(None, max_length=150)
    account_type: Literal["citizen", "data_contributor"] = "citizen"


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(..., min_length=10)
    account_type: Literal["citizen", "data_contributor"] = "citizen"
    organization: Optional[str] = Field(None, max_length=150)


class AdminUserCreateRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=10, max_length=128)
    role: Literal["citizen", "data_contributor", "officer", "supervisor", "admin"]
    organization: Optional[str] = None
    agency_id: Optional[int] = None
    is_approved: bool = True


class AdminUserUpdateRequest(BaseModel):
    is_approved: Optional[bool] = None
    is_active: Optional[bool] = None
    agency_id: Optional[int] = None


class AgencyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=50)
    agency_type: Literal["ULB", "SPCB", "JAL_BOARD", "DGC"]


def _serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "auth_provider": getattr(user, "auth_provider", "local"),
        "organization": user.organization,
        "agency_id": user.agency_id,
        "is_active": user.is_active,
        "is_approved": user.is_approved,
        "is_demo": user.is_demo,
    }


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/api/auth",
        max_age=settings.refresh_token_expire_days * 24 * 3600,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/api/auth",
    )


@router.post(
    "/auth/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(public_policy)]
)
def register_user(
    payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Register a citizen or pending data_contributor account."""
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email is already registered.")

    try:
        validate_password_policy(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    is_approved = payload.account_type == UserRole.CITIZEN.value
    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.account_type,
        organization=payload.organization,
        is_active=True,
        is_approved=is_approved,
        is_demo=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}


@router.post("/auth/login", dependencies=[Depends(public_policy)])
def login_user(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Authenticate with email/password and issue access JWT + httpOnly refresh cookie."""
    normalized_email = payload.email.strip().lower()
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"{normalized_email}:{client_host}"

    retry_after = login_rate_limiter.check_allowed(rate_key)
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.query(User).filter(User.email == normalized_email).first()
    hashed_pw = str(user.hashed_password) if user is not None and user.hashed_password else None
    if user is None or not verify_password(payload.password, hashed_pw):
        backoff = login_rate_limiter.record_failure(rate_key)
        headers = {"Retry-After": str(backoff)} if backoff > 0 else None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers=headers,
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    if not user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Contributor account is pending administrator approval.",
        )

    login_rate_limiter.reset(rate_key)
    access_token = create_access_token(user)
    raw_refresh, _ = issue_refresh_token(db, user)
    _set_refresh_cookie(response, raw_refresh)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.get("/auth/providers", dependencies=[Depends(public_policy)])
def list_auth_providers() -> dict[str, Any]:
    """Return configured third-party sign-in providers for the frontend."""
    settings = get_settings()
    client_id = settings.google_client_id.strip()
    return {
        "google_enabled": bool(client_id),
        "google_client_id": client_id or None,
    }


@router.post("/auth/google", dependencies=[Depends(public_policy)])
def google_sign_in(
    payload: GoogleAuthRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Sign up or sign in using a verified Google Identity Services ID token."""
    settings = get_settings()
    client_id = settings.google_client_id.strip()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Sign-In is not configured on this server (set GOOGLE_CLIENT_ID).",
        )

    client_host = request.client.host if request.client else "unknown"
    rate_key = f"google:{client_host}"
    retry_after = login_rate_limiter.check_allowed(rate_key)
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        claims = verify_google_id_token(payload.id_token, client_id)
    except InvalidTokenError as exc:
        backoff = login_rate_limiter.record_failure(rate_key)
        headers = {"Retry-After": str(backoff)} if backoff > 0 else None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers=headers,
        ) from exc

    login_rate_limiter.reset(rate_key)
    google_sub = str(claims["sub"]).strip()
    normalized_email = str(claims["email"]).strip().lower()
    display_name = str(claims.get("name") or normalized_email.split("@")[0]).strip()[:150]

    user = db.query(User).filter(User.google_sub == google_sub).first()
    if user is None:
        user = db.query(User).filter(User.email == normalized_email).first()
        if user is not None:
            existing_sub = str(user.google_sub) if user.google_sub else None
            if existing_sub and existing_sub != google_sub:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email is already linked to a different Google account.",
                )
            setattr(user, "google_sub", google_sub)
            db.commit()
            db.refresh(user)
        else:
            is_approved = payload.account_type == UserRole.CITIZEN.value
            user = User(
                email=normalized_email,
                full_name=display_name,
                hashed_password=None,
                auth_provider="google",
                google_sub=google_sub,
                role=payload.account_type,
                organization=payload.organization,
                is_active=True,
                is_approved=is_approved,
                is_demo=False,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            if not user.is_approved:
                return {
                    "pending_approval": True,
                    "user": _serialize_user(user),
                }

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    if not user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Contributor account is pending administrator approval.",
        )

    access_token = create_access_token(user)
    raw_refresh, _ = issue_refresh_token(db, user)
    _set_refresh_cookie(response, raw_refresh)
    return {
        "pending_approval": False,
        "access_token": access_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/auth/refresh", dependencies=[Depends(public_policy)])
def refresh_access_token(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: Annotated[Optional[str], Cookie()] = None,
) -> dict[str, Any]:
    """Rotate the httpOnly refresh token and return a new short-lived access token."""
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )

    try:
        user, new_raw, _ = rotate_refresh_token(db, refresh_token)
    except (TokenReuseError, InvalidTokenError) as exc:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    _set_refresh_cookie(response, new_raw)
    access_token = create_access_token(user)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/auth/logout", dependencies=[Depends(public_policy)])
def logout_user(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: Annotated[Optional[str], Cookie()] = None,
) -> dict[str, Any]:
    """Revoke current refresh token and clear cookie."""
    if refresh_token:
        revoke_refresh_token(db, refresh_token)
    _clear_refresh_cookie(response)
    return {"success": True}


@router.get("/auth/me")
def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
    """Return the authenticated user's profile."""
    return {"user": _serialize_user(current_user)}


@router.get("/admin/users")
def list_users(
    _admin: Annotated[User, Depends(require_permission("admin:users"))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List users with pagination (admin only)."""
    users = db.query(User).order_by(User.id.asc()).offset(offset).limit(limit).all()
    return [_serialize_user(u) for u in users]


@router.post("/admin/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminUserCreateRequest,
    _admin: Annotated[User, Depends(require_permission("admin:users"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Create a user with any role and optional agency assignment (admin only)."""
    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == normalized_email).first() is not None:
        raise HTTPException(status_code=409, detail="Email is already registered.")

    try:
        validate_password_policy(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.role in (UserRole.OFFICER.value, UserRole.SUPERVISOR.value):
        if payload.agency_id is None:
            raise HTTPException(
                status_code=400, detail="Officers and supervisors require an agency_id."
            )
        if db.query(Agency).filter(Agency.id == payload.agency_id).first() is None:
            raise HTTPException(status_code=404, detail="Agency not found.")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        organization=payload.organization,
        agency_id=payload.agency_id,
        is_active=True,
        is_approved=payload.is_approved,
        is_demo=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}


@router.patch("/admin/users/{user_id}")
def admin_update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    _admin: Annotated[User, Depends(require_permission("admin:users"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Approve contributors, toggle active status, or update agency assignment."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.is_approved is not None:
        setattr(user, "is_approved", payload.is_approved)
    if payload.is_active is not None:
        setattr(user, "is_active", payload.is_active)
    if payload.agency_id is not None:
        if db.query(Agency).filter(Agency.id == payload.agency_id).first() is None:
            raise HTTPException(status_code=404, detail="Agency not found.")
        setattr(user, "agency_id", payload.agency_id)

    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}


@router.get("/admin/agencies")
def list_agencies(
    _admin: Annotated[User, Depends(require_permission("admin:agencies"))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List municipal/environmental agencies with pagination (admin only)."""
    agencies = db.query(Agency).order_by(Agency.id.asc()).offset(offset).limit(limit).all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "code": a.code,
            "agency_type": a.agency_type,
        }
        for a in agencies
    ]


@router.post("/admin/agencies", status_code=status.HTTP_201_CREATED)
def create_agency(
    payload: AgencyCreateRequest,
    _admin: Annotated[User, Depends(require_permission("admin:agencies"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Create a new agency (admin only)."""
    existing = db.query(Agency).filter(Agency.code == payload.code.strip().upper()).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Agency code already exists.")

    agency = Agency(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        agency_type=payload.agency_type,
    )
    db.add(agency)
    db.commit()
    db.refresh(agency)
    return {
        "agency": {
            "id": agency.id,
            "name": agency.name,
            "code": agency.code,
            "agency_type": agency.agency_type,
        }
    }
