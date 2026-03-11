"""
JWT Verification Module for Trading Engine

Verifies JWT access tokens issued by the Node.js security layer.
Extracts user identity and roles for authorization decisions.
Compatible with FastAPI and Flask via decorator pattern.

Dependencies: python-jose[cryptography], pydantic
"""

import os
import functools
import logging
from dataclasses import dataclass, field
from typing import Optional

from jose import jwt, JWTError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ISSUER = os.getenv("JWT_ISSUER", "open-trade")


@dataclass(frozen=True)
class UserPayload:
    """Decoded user identity from a verified JWT token."""

    user_id: str
    email: str
    roles: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    token_id: str = ""


# ---------------------------------------------------------------------------
# Core verification
# ---------------------------------------------------------------------------


class JWTVerificationError(Exception):
    """Raised when a JWT token cannot be verified."""


def verify_token(
    token: str,
    secret: Optional[str] = None,
    issuer: Optional[str] = None,
    algorithms: Optional[list[str]] = None,
) -> UserPayload:
    """
    Verify and decode a JWT access token.

    Args:
        token: The raw JWT string (without 'Bearer ' prefix).
        secret: Override for JWT_SECRET env var.
        issuer: Override for JWT_ISSUER env var.
        algorithms: Override for allowed algorithms.

    Returns:
        UserPayload with decoded user data.

    Raises:
        JWTVerificationError: If the token is invalid, expired, or untrusted.
    """
    _secret = secret or JWT_SECRET
    _issuer = issuer or JWT_ISSUER
    _algorithms = algorithms or [JWT_ALGORITHM]

    if not _secret:
        raise JWTVerificationError("JWT_SECRET is not configured")

    try:
        payload = jwt.decode(
            token,
            _secret,
            algorithms=_algorithms,
            issuer=_issuer,
            options={
                "require_exp": True,
                "require_iat": True,
            },
        )
    except JWTError as exc:
        raise JWTVerificationError(f"Token verification failed: {exc}") from exc

    user_id = payload.get("userId", "")
    if not user_id:
        raise JWTVerificationError("Token missing userId claim")

    return UserPayload(
        user_id=user_id,
        email=payload.get("email", ""),
        roles=payload.get("roles", []),
        permissions=payload.get("permissions", []),
        token_id=payload.get("jti", ""),
    )


def extract_bearer_token(authorization_header: str) -> str:
    """
    Extract the token from an 'Authorization: Bearer <token>' header value.

    Raises:
        JWTVerificationError: If the header format is invalid.
    """
    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise JWTVerificationError("Missing or malformed Authorization header")
    return authorization_header[7:]


# ---------------------------------------------------------------------------
# Role checking
# ---------------------------------------------------------------------------


def has_role(user: UserPayload, role: str) -> bool:
    """Check if user has a specific role."""
    return role in user.roles


def has_any_role(user: UserPayload, roles: list[str]) -> bool:
    """Check if user has any of the specified roles."""
    return bool(set(user.roles) & set(roles))


def require_roles(*required_roles: str):
    """
    Decorator that enforces role-based access on a handler function.

    The decorated function must accept a `user: UserPayload` keyword argument
    (injected by the auth middleware or manually).

    Usage with FastAPI:
        @app.get("/admin/settings")
        @require_roles("admin")
        async def get_settings(user: UserPayload = Depends(get_current_user)):
            ...

    Usage with plain functions:
        @require_roles("admin", "trader")
        def execute_trade(user: UserPayload, ...):
            ...
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            user: Optional[UserPayload] = kwargs.get("user")
            if user is None:
                raise JWTVerificationError("No user context provided")
            if not has_any_role(user, list(required_roles)):
                raise PermissionError(
                    f"User {user.user_id} with roles {user.roles} "
                    f"lacks required role(s): {list(required_roles)}"
                )
            return func(*args, **kwargs)

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            user: Optional[UserPayload] = kwargs.get("user")
            if user is None:
                raise JWTVerificationError("No user context provided")
            if not has_any_role(user, list(required_roles)):
                raise PermissionError(
                    f"User {user.user_id} with roles {user.roles} "
                    f"lacks required role(s): {list(required_roles)}"
                )
            return await func(*args, **kwargs)

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# FastAPI integration helpers
# ---------------------------------------------------------------------------


def fastapi_auth_dependency(secret: Optional[str] = None):
    """
    Returns a FastAPI Depends-compatible callable that extracts and verifies
    the JWT from the Authorization header.

    Usage:
        from fastapi import Depends
        get_user = fastapi_auth_dependency()

        @app.get("/me")
        async def me(user: UserPayload = Depends(get_user)):
            return {"user_id": user.user_id}
    """

    async def _get_current_user(authorization: str = "") -> UserPayload:
        # FastAPI will inject the header via Header(...) in real usage;
        # this is a simplified version for illustration.
        token = extract_bearer_token(authorization)
        return verify_token(token, secret=secret)

    return _get_current_user
