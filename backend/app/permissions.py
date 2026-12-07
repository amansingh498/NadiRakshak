from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.database import User, UserRole
from app.services.auth import InvalidTokenError, decode_access_token

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "anonymous": frozenset({"public:read"}),
    UserRole.CITIZEN.value: frozenset(
        {
            "public:read",
            "incident:create",
            "incident:read_own",
        }
    ),
    UserRole.DATA_CONTRIBUTOR.value: frozenset(
        {
            "public:read",
            "measurement:create",
            "measurement:bulk_upload",
        }
    ),
    UserRole.OFFICER.value: frozenset(
        {
            "public:read",
            "incident:list_agency",
            "incident:read_agency",
            "incident:transition",
        }
    ),
    UserRole.SUPERVISOR.value: frozenset(
        {
            "public:read",
            "incident:list_agency",
            "incident:read_agency",
            "incident:transition",
            "incident:assign",
            "incident:close",
        }
    ),
    UserRole.ADMIN.value: frozenset(
        {
            "public:read",
            "incident:list_all",
            "incident:read_all",
            "incident:transition",
            "incident:assign",
            "incident:close",
            "measurement:create",
            "measurement:bulk_upload",
            "admin:users",
            "admin:agencies",
            "admin:standards",
            "demo:seed",
        }
    ),
}

_bearer_scheme = HTTPBearer(auto_error=False)


def has_permission(role: str, permission: str) -> bool:
    """Return True if the given role grants the requested permission."""
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def public_policy() -> None:
    """Explicit marker dependency for intentionally public endpoints."""
    return None


setattr(public_policy, "__auth_policy__", "public")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate Bearer JWT and return the active, approved User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = int(payload["sub"])
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is pending administrator approval.",
        )
    return user


setattr(get_current_user, "__auth_policy__", "authenticated")


def require_permission(permission: str) -> Callable[..., User]:
    """Return a FastAPI dependency enforcing a named permission."""

    def _permission_dependency(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if not has_permission(str(current_user.role), permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return current_user

    setattr(_permission_dependency, "__auth_policy__", permission)
    return _permission_dependency
